"""Helper for recording team audit/activity logs safely."""

import logging
import uuid

from sqlalchemy.orm import Session

from app.models.activity import ActivityLog
from app.models.user import User

logger = logging.getLogger("utbk.activity")


def record_activity(
    db: Session,
    user: User | None,
    action: str,
    entity_type: str,
    summary: str,
    entity_id: str | uuid.UUID | None = None,
) -> None:
    """Append an ActivityLog entry inside the caller's session without crashing on synthetic users."""
    try:
        actor_id = None
        actor_name = "Sistem"
        actor_username = None
        actor_role = "system"

        if user is not None:
            actor_id = None if user.id == uuid.UUID(int=0) else user.id
            actor_name = (user.full_name or user.username or "Tim")[:120]
            actor_username = user.username
            actor_role = user.role or "tutor"

        entry = ActivityLog(
            actor_user_id=actor_id,
            actor_name=actor_name,
            actor_username=actor_username,
            actor_role=actor_role,
            action=action[:64],
            entity_type=entity_type[:40],
            entity_id=str(entity_id) if entity_id is not None else None,
            summary=summary[:400],
        )
        db.add(entry)
        db.commit()
    except Exception:
        logger.exception("Failed to write activity log: %s %s", action, entity_type)
        try:
            db.rollback()
        except Exception:
            pass
