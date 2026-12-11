"""Activity log query endpoints for tracking team edits, imports, and restores."""

from datetime import datetime
import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.activity import ActivityLog

router = APIRouter(prefix="/activity", tags=["Activity History"])


class ActivityLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    actor_user_id: uuid.UUID | None
    actor_name: str
    actor_username: str | None
    actor_role: str
    action: str
    entity_type: str
    entity_id: str | None
    summary: str
    created_at: datetime


@router.get("", response_model=list[ActivityLogOut])
def list_activity_logs(
    entity_type: str | None = None,
    limit: int = 100,
    db: Session = Depends(get_db),
) -> list[ActivityLog]:
    """List recent team activity entries newest-first, optionally filtered by entity_type."""
    stmt = select(ActivityLog).order_by(ActivityLog.created_at.desc())
    if entity_type and entity_type.strip() and entity_type != "all":
        stmt = stmt.where(ActivityLog.entity_type == entity_type.strip())
    stmt = stmt.limit(min(max(limit, 1), 200))
    return list(db.scalars(stmt).all())
