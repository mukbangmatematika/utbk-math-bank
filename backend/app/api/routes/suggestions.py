"""Suggestions & Feedback board routes with Process / Done / Denied status checklist."""

from datetime import datetime
from typing import Literal
import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_user
from app.models.suggestion import Suggestion
from app.models.user import User

router = APIRouter(prefix="/suggestions", tags=["Suggestions & Feedback"])

SuggestionCategory = Literal["ui_ux", "feature", "bug", "content", "other"]
SuggestionPriority = Literal["low", "medium", "high"]
SuggestionStatus = Literal["process", "done", "denied"]


class SuggestionCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    description: str = Field(default="", max_length=4000)
    category: SuggestionCategory = "ui_ux"
    priority: SuggestionPriority = "medium"


class SuggestionUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    category: SuggestionCategory | None = None
    priority: SuggestionPriority | None = None
    status: SuggestionStatus | None = None
    admin_note: str | None = Field(default=None, max_length=2000)


class SuggestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    description: str
    category: str
    priority: str
    status: str
    admin_note: str | None
    author_user_id: uuid.UUID | None
    author_name: str
    author_username: str | None
    created_at: datetime
    updated_at: datetime


class SuggestionListOut(BaseModel):
    counts: dict[str, int]
    items: list[SuggestionOut]


@router.get("", response_model=SuggestionListOut)
def list_suggestions(
    status: Literal["all", "process", "done", "denied"] = "all",
    db: Session = Depends(get_db),
) -> SuggestionListOut:
    """List team suggestions ordered by active status (process first) and newest first."""
    count_rows = db.execute(
        select(Suggestion.status, func.count(Suggestion.id)).group_by(Suggestion.status)
    ).all()
    counts = {"all": 0, "process": 0, "done": 0, "denied": 0}
    for st, cnt in count_rows:
        if st in counts:
            counts[st] = int(cnt)
        counts["all"] += int(cnt)

    status_rank = case(
        (Suggestion.status == "process", 0),
        (Suggestion.status == "done", 1),
        else_=2,
    )
    stmt = select(Suggestion).order_by(status_rank.asc(), Suggestion.created_at.desc())
    if status != "all":
        stmt = stmt.where(Suggestion.status == status)

    items = list(db.scalars(stmt).all())
    return SuggestionListOut(counts=counts, items=[SuggestionOut.model_validate(x) for x in items])


@router.post("", response_model=SuggestionOut, status_code=201)
def create_suggestion(
    payload: SuggestionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_user),
) -> SuggestionOut:
    """Create a new UI/UX or feature suggestion starting in 'process' status."""
    cleaned_title = payload.title.strip()
    if len(cleaned_title) < 2:
        raise HTTPException(status_code=400, detail="Judul saran minimal 2 karakter.")

    author_id = None if current_user.id == uuid.UUID(int=0) else current_user.id
    item = Suggestion(
        title=cleaned_title,
        description=(payload.description or "").strip(),
        category=payload.category,
        priority=payload.priority,
        status="process",
        author_user_id=author_id,
        author_name=current_user.full_name or current_user.username or "Tim",
        author_username=current_user.username,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return SuggestionOut.model_validate(item)


@router.patch("/{suggestion_id}", response_model=SuggestionOut)
def update_suggestion(
    suggestion_id: uuid.UUID,
    payload: SuggestionUpdate,
    db: Session = Depends(get_db),
) -> SuggestionOut:
    """Update suggestion status checklist (process / done / denied), note, or details."""
    item = db.get(Suggestion, suggestion_id)
    if not item:
        raise HTTPException(status_code=404, detail="Saran tidak ditemukan.")

    data = payload.model_dump(exclude_unset=True)
    if "title" in data:
        cleaned = (data["title"] or "").strip()
        if len(cleaned) < 2:
            raise HTTPException(status_code=400, detail="Judul saran minimal 2 karakter.")
        data["title"] = cleaned
    if "description" in data and data["description"] is not None:
        data["description"] = data["description"].strip()
    if "admin_note" in data and data["admin_note"] is not None:
        data["admin_note"] = data["admin_note"].strip() or None

    for field, val in data.items():
        setattr(item, field, val)

    db.commit()
    db.refresh(item)
    return SuggestionOut.model_validate(item)


@router.delete("/{suggestion_id}", status_code=204)
def delete_suggestion(
    suggestion_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> None:
    """Delete a suggestion entry."""
    item = db.get(Suggestion, suggestion_id)
    if not item:
        raise HTTPException(status_code=404, detail="Saran tidak ditemukan.")
    db.delete(item)
    db.commit()
