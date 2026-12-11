"""Google Drive OAuth 2.0 and document sync endpoints."""

import uuid

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_admin, require_user
from app.models.document import SourceDocument
from app.schemas.dashboard import DriveStatusOut
from app.services.storage.gdrive import GoogleDriveService
from app.services.storage.local_store import LocalStorageService

router = APIRouter(prefix="/storage/gdrive", tags=["Storage & Google Drive"])


@router.get("/status", response_model=DriveStatusOut, dependencies=[Depends(require_user)])
def get_gdrive_status(db: Session = Depends(get_db)) -> DriveStatusOut:
    """Return real configuration and OAuth authentication status for Google Drive."""
    status = GoogleDriveService(db=db).get_status()
    return DriveStatusOut(**status.__dict__)


@router.get("/auth-url", dependencies=[Depends(require_admin)])
def get_gdrive_auth_url(db: Session = Depends(get_db)) -> dict[str, str]:
    """Generate a Google OAuth 2.0 authorization URL when client secrets are configured."""
    gdrive = GoogleDriveService(db=db)
    status = gdrive.get_status()
    if not status.enabled:
        raise HTTPException(
            status_code=400,
            detail="Enable GOOGLE_DRIVE_ENABLED=true in backend/.env before starting OAuth.",
        )
    if not status.client_secrets_present:
        raise HTTPException(
            status_code=400,
            detail="Missing Google OAuth client secrets JSON. Place it at backend/secrets/google_oauth_client.json.",
        )
    auth_url, state = gdrive.create_authorization_url()
    return {"auth_url": auth_url, "state": state}


@router.get("/callback", response_class=HTMLResponse)
def gdrive_oauth_callback(
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    db: Session = Depends(get_db),
):
    """Handle Google OAuth 2.0 redirect callback and persist refresh token in DB and locally."""
    if error:
        return HTMLResponse(
            f"<h2>Google Drive Authorization Failed</h2><p>{error}</p>", status_code=400
        )
    if not code:
        return HTMLResponse("<h2>Missing authorization code.</h2>", status_code=400)

    gdrive = GoogleDriveService(db=db)
    try:
        gdrive.exchange_code(code=code, state=state)
        folders = gdrive.ensure_folder_hierarchy()
    except Exception as exc:
        return HTMLResponse(
            f"<h2>Failed to complete OAuth exchange</h2><pre>{exc}</pre>", status_code=500
        )

    return HTMLResponse(
        f"""
        <html>
          <body style="font-family: system-ui, sans-serif; padding: 2rem;">
            <h2>Google Drive Berhasil Terhubung</h2>
            <p>Folder struktur <code>UTBK_Math_Bank_App</code> telah disiapkan (Root ID: {folders['root']}).</p>
            <p>Anda dapat menutup tab ini dan kembali ke aplikasi.</p>
          </body>
        </html>
        """
    )


@router.post("/disconnect", dependencies=[Depends(require_admin)])
def disconnect_gdrive(db: Session = Depends(get_db)) -> dict[str, bool]:
    """Remove persisted OAuth token."""
    removed = GoogleDriveService(db=db).disconnect()
    return {"disconnected": removed}


@router.post("/sync-document/{document_id}", dependencies=[Depends(require_user)])
def sync_document_to_drive(document_id: uuid.UUID, db: Session = Depends(get_db)) -> dict[str, int]:
    """Upload unsynced original files for a document to Google Drive."""
    doc = db.get(SourceDocument, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Source document not found.")

    gdrive = GoogleDriveService(db=db)
    status = gdrive.get_status()
    if not (status.enabled and status.authenticated):
        raise HTTPException(status_code=400, detail=status.message)

    local_store = LocalStorageService()
    synced_count = 0
    for f in doc.files:
        if f.gdrive_file_id:
            continue
        file_path = local_store.resolve_safe_path(f.local_path)
        if not file_path.exists():
            continue
        subfolder = "01_Original_Sources"
        uploaded = gdrive.upload_file(
            local_path=file_path,
            mime_type=f.mime_type,
            subfolder=subfolder,
            target_name=f"{doc.id}_{f.stored_filename}",
        )
        f.gdrive_file_id = uploaded["file_id"]
        f.gdrive_web_link = uploaded["web_view_link"]
        f.storage_backend = "gdrive_synced"
        synced_count += 1

    db.commit()
    return {"synced_files": synced_count}
