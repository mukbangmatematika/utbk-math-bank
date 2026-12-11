"""Password hashing, signed session tokens, and FastAPI RBAC dependencies."""

import base64
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
from pathlib import Path
import secrets
import uuid

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import SessionLocal, get_db
from app.models.system import SystemSetting
from app.models.user import User

SESSION_COOKIE_NAME = "utbk_session"
PBKDF2_ITERATIONS = 260_000


def hash_password(plain_password: str) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256 with a random 16-byte salt."""
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", plain_password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${dk.hex()}"


def verify_password(plain_password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2 hash in constant time."""
    try:
        algo, iter_str, salt_hex, hash_hex = stored_hash.split("$")
        if algo != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac(
            "sha256",
            plain_password.encode("utf-8"),
            bytes.fromhex(salt_hex),
            int(iter_str),
        )
        return hmac.compare_digest(dk.hex(), hash_hex)
    except Exception:
        return False


def get_signing_secret() -> str:
    """Return configured AUTH_SECRET_KEY or resolve/persist one in DB (with local file fallback)."""
    settings = get_settings()
    if settings.auth_secret_key.strip():
        return settings.auth_secret_key.strip()

    try:
        with SessionLocal() as db:
            setting = db.get(SystemSetting, "auth_signing_secret")
            if setting and isinstance(setting.value_json, dict):
                val = str(setting.value_json.get("secret", "")).strip()
                if val:
                    return val
            generated = secrets.token_hex(32)
            if setting:
                setting.value_json = {"secret": generated}
            else:
                db.add(SystemSetting(key="auth_signing_secret", value_json={"secret": generated}))
            db.commit()
            return generated
    except Exception:
        pass

    secret_file = Path(settings.google_oauth_token_file).resolve().parent / ".auth_secret"
    secret_file.parent.mkdir(parents=True, exist_ok=True)
    if secret_file.exists():
        val = secret_file.read_text(encoding="utf-8").strip()
        if val:
            return val
    generated = secrets.token_hex(32)
    secret_file.write_text(generated, encoding="utf-8")
    return generated


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def create_session_token(user: User) -> str:
    """Create a signed HMAC-SHA256 stateless token for an authenticated user."""
    settings = get_settings()
    exp = int((datetime.now(timezone.utc) + timedelta(hours=settings.auth_session_hours)).timestamp())
    payload = {
        "sub": str(user.id),
        "username": user.username,
        "role": user.role,
        "exp": exp,
    }
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    sig = hmac.new(
        get_signing_secret().encode("utf-8"),
        payload_b64.encode("ascii"),
        hashlib.sha256,
    ).digest()
    return f"{payload_b64}.{_b64url_encode(sig)}"


def decode_session_token(token: str) -> dict | None:
    """Verify signature & expiry of a session token; return payload dict or None."""
    try:
        payload_b64, sig_b64 = token.split(".", 1)
        expected = hmac.new(
            get_signing_secret().encode("utf-8"),
            payload_b64.encode("ascii"),
            hashlib.sha256,
        ).digest()
        if not hmac.compare_digest(expected, _b64url_decode(sig_b64)):
            return None
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(datetime.now(timezone.utc).timestamp()):
            return None
        return payload
    except Exception:
        return None


def _extract_token(request: Request) -> str | None:
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()
    cookie_token = request.cookies.get(SESSION_COOKIE_NAME)
    if cookie_token:
        return cookie_token.strip()
    return None


def _matches_agent_key(request: Request) -> bool:
    """Check optional X-Agent-Key or Bearer token against configured internal AGENT_ACCESS_KEY."""
    expected = get_settings().agent_access_key.strip()
    if not expected:
        return False

    header_key = request.headers.get("X-Agent-Key", "").strip()
    if header_key and hmac.compare_digest(header_key, expected):
        return True

    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        bearer_val = auth_header[7:].strip()
        if bearer_val and hmac.compare_digest(bearer_val, expected):
            return True

    return False


def get_optional_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    """Resolve the currently logged-in active User (or internal Agent bridge) if valid credentials exist."""
    if _matches_agent_key(request):
        admin = db.scalar(
            select(User)
            .where(User.role == "admin", User.is_active.is_(True))
            .order_by(User.created_at.asc())
            .limit(1)
        )
        if admin:
            return admin
        return User(
            id=uuid.UUID(int=0),
            username="antigravity_agent",
            full_name="Antigravity Agent",
            role="admin",
            password_hash="",
            is_active=True,
        )

    token = _extract_token(request)
    if not token:
        return None
    payload = decode_session_token(token)
    if not payload or not payload.get("sub"):
        return None
    try:
        user_id = uuid.UUID(payload["sub"])
    except ValueError:
        return None
    user = db.get(User, user_id)
    if not user or not user.is_active:
        return None
    return user


def require_user(request: Request, db: Session = Depends(get_db)) -> User:
    """Require an authenticated user when AUTH_ENABLED=true."""
    settings = get_settings()
    if not settings.auth_enabled:
        return User(
            id=uuid.UUID(int=0),
            username="local_admin",
            full_name="Local Admin",
            role="admin",
            password_hash="",
            is_active=True,
        )

    user = get_optional_user(request, db)
    if not user:
        raise HTTPException(
            status_code=401,
            detail="Silakan login terlebih dahulu untuk mengakses aplikasi.",
        )
    return user


def require_admin(user: User = Depends(require_user)) -> User:
    """Require an authenticated Admin user (blocks coworker/tutor role with 403)."""
    if user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Akses ditolak: fitur ini khusus untuk Admin.",
        )
    return user
