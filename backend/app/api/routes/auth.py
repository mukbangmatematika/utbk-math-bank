"""Authentication, first-time Admin setup, and Admin user management routes."""

from datetime import datetime, timezone
from typing import Literal
import uuid

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import (
    SESSION_COOKIE_NAME,
    create_session_token,
    get_optional_user,
    hash_password,
    require_admin,
    verify_password,
)
from app.models.user import User

router = APIRouter(prefix="/auth", tags=["Authentication & Users"])


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    username: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime
    last_login_at: datetime | None


class AuthStatusOut(BaseModel):
    auth_enabled: bool
    needs_setup: bool
    user: UserOut | None = None


class SetupAdminRequest(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9_.-]+$")
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=6, max_length=128)


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class LoginResponse(BaseModel):
    access_token: str
    user: UserOut


class CreateUserRequest(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9_.-]+$")
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=6, max_length=128)
    role: Literal["admin", "tutor"] = "tutor"


class UpdateUserRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    role: Literal["admin", "tutor"] | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=6, max_length=128)


def _set_session_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=settings.auth_cookie_secure,
        max_age=settings.auth_session_hours * 3600,
        path="/",
    )


@router.get("/status", response_model=AuthStatusOut)
def get_auth_status(
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
) -> AuthStatusOut:
    """Check whether authentication is enabled, whether initial Admin setup is needed, and current user."""
    settings = get_settings()
    user_count = db.scalar(select(func.count(User.id))) or 0
    return AuthStatusOut(
        auth_enabled=settings.auth_enabled,
        needs_setup=(user_count == 0),
        user=UserOut.model_validate(current_user) if current_user else None,
    )


@router.post("/setup", response_model=LoginResponse, status_code=201)
def setup_initial_admin(
    payload: SetupAdminRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> LoginResponse:
    """Create the very first Admin account when no users exist yet."""
    existing_count = db.scalar(select(func.count(User.id))) or 0
    if existing_count > 0:
        raise HTTPException(
            status_code=409,
            detail="Akun Admin sudah terdaftar. Silakan login menggunakan akun yang ada.",
        )

    admin = User(
        username=payload.username.strip().lower(),
        full_name=payload.full_name.strip(),
        role="admin",
        password_hash=hash_password(payload.password),
        is_active=True,
        last_login_at=datetime.now(timezone.utc),
    )
    db.add(admin)
    db.commit()
    db.refresh(admin)

    token = create_session_token(admin)
    _set_session_cookie(response, token)
    return LoginResponse(access_token=token, user=UserOut.model_validate(admin))


@router.post("/login", response_model=LoginResponse)
def login(
    payload: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> LoginResponse:
    """Authenticate with username & password and issue an HttpOnly session cookie."""
    uname = payload.username.strip().lower()
    user = db.scalar(select(User).where(User.username == uname))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Username atau password salah.")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Akun ini sedang dinonaktifkan oleh Admin.")

    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(user)

    token = create_session_token(user)
    _set_session_cookie(response, token)
    return LoginResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/logout")
def logout(response: Response) -> dict[str, bool]:
    """Clear the session cookie."""
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    return {"logged_out": True}


@router.get("/users", response_model=list[UserOut])
def list_users(
    _admin: User = Depends(require_admin), db: Session = Depends(get_db)
) -> list[User]:
    """Admin-only: list all registered Admin and Coworker (Tutor) accounts."""
    return list(db.scalars(select(User).order_by(User.created_at.asc())).all())


@router.post("/users", response_model=UserOut, status_code=201)
def create_user(
    payload: CreateUserRequest,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> User:
    """Admin-only: create a Coworker (tutor) or additional Admin account."""
    uname = payload.username.strip().lower()
    if db.scalar(select(User).where(User.username == uname)):
        raise HTTPException(status_code=409, detail="Username sudah dipakai.")

    user = User(
        username=uname,
        full_name=payload.full_name.strip(),
        role=payload.role,
        password_hash=hash_password(payload.password),
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: uuid.UUID,
    payload: UpdateUserRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> User:
    """Admin-only: update coworker name, role, active flag, or reset password."""
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=404, detail="Akun pengguna tidak ditemukan.")

    # Guard: never lock out the last active admin
    if target.role == "admin" and (payload.is_active is False or payload.role == "tutor"):
        active_admins = (
            db.scalar(
                select(func.count(User.id)).where(User.role == "admin", User.is_active.is_(True))
            )
            or 0
        )
        if active_admins <= 1:
            raise HTTPException(
                status_code=400, detail="Tidak bisa menonaktifkan atau menurunkan Admin terakhir."
            )

    if payload.full_name is not None:
        target.full_name = payload.full_name.strip()
    if payload.role is not None:
        target.role = payload.role
    if payload.is_active is not None:
        target.is_active = payload.is_active
    if payload.password:
        target.password_hash = hash_password(payload.password)

    db.commit()
    db.refresh(target)
    return target


@router.delete("/users/{user_id}", status_code=204)
def delete_user(
    user_id: uuid.UUID,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> None:
    """Admin-only: delete a coworker account (cannot delete own account)."""
    if admin.id == user_id:
        raise HTTPException(status_code=400, detail="Tidak bisa menghapus akun sendiri.")
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=404, detail="Akun pengguna tidak ditemukan.")
    db.delete(target)
    db.commit()
