"""Health check endpoint reporting real DB, Gemini, and Google Drive status."""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.schemas.dashboard import DriveStatusOut, HealthOut
from app.services.storage.gdrive import GoogleDriveService

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthOut)
def health_check(db: Session = Depends(get_db)) -> HealthOut:
    """Verify database connectivity and report real integration configuration status."""
    settings = get_settings()
    db_connected = False
    try:
        db.execute(text("SELECT 1"))
        db_connected = True
    except Exception:
        db_connected = False

    drive_status = GoogleDriveService(db=db).get_status()
    return HealthOut(
        status="ok" if db_connected else "degraded",
        app_name=settings.app_name,
        database_dialect="postgresql" if settings.is_postgres else "sqlite",
        database_connected=db_connected,
        gemini_api_configured=bool(settings.gemini_api_key.strip()),
        google_drive=DriveStatusOut(**drive_status.__dict__),
    )
