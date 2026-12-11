"""Full backup, download, and restore API routes (Phase 7)."""

from datetime import datetime, timezone
import logging

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.routes.storage import sync_all_unsynced_assets_to_drive
from app.core.database import get_db
from app.core.security import require_admin
from app.models.system import SystemSetting
from app.models.user import User
from app.services.activity import record_activity
from app.services.backup.backup_service import BackupError, BackupService
from app.services.storage.gdrive import GDRIVE_TOKEN_SETTING_KEY, GoogleDriveService
from app.services.storage.local_store import sanitize_filename

router = APIRouter(prefix="/backups", tags=["Backup & Restore"])
logger = logging.getLogger("utbk.backup")

RESTORE_CONFIRMATION = "RESTORE"


class CreateBackupRequest(BaseModel):
    include_files: bool = True
    label: str | None = Field(default=None, max_length=60)
    upload_to_drive: bool = True


class RestoreBackupRequest(BaseModel):
    confirm_text: str
    restore_files: bool = True


def _require_confirmation(confirm_text: str) -> None:
    if (confirm_text or "").strip() != RESTORE_CONFIRMATION:
        raise HTTPException(
            status_code=400,
            detail=f"Restore akan MENGGANTI seluruh isi database. Ketik '{RESTORE_CONFIRMATION}' untuk konfirmasi.",
        )


@router.get("")
def list_backups() -> list[dict]:
    """List all backup archives stored locally."""
    return BackupService().list_backups()


@router.post("", status_code=201)
def create_backup(
    payload: CreateBackupRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> dict:
    """Create a full backup ZIP and, if Google Drive is connected, upload a copy."""
    service = BackupService()
    try:
        summary = service.create_backup(db, include_files=payload.include_files, label=payload.label)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Gagal membuat backup: {exc}") from exc

    summary["gdrive_file_id"] = None
    summary["gdrive_message"] = "Google Drive belum terhubung; backup disimpan lokal."
    if payload.upload_to_drive:
        gdrive = GoogleDriveService(db=db)
        status = gdrive.get_status()
        if status.enabled and status.authenticated:
            try:
                uploaded = gdrive.upload_file(
                    service.backups_dir / summary["filename"],
                    "application/zip",
                    subfolder="04_Database_Backups",
                )
                summary["gdrive_file_id"] = uploaded["file_id"]
                summary["gdrive_message"] = "Backup juga diunggah ke Google Drive (04_Database_Backups)."
            except Exception as exc:
                logger.exception("Drive upload of backup failed")
                summary["gdrive_message"] = f"Backup lokal berhasil, unggah ke Drive gagal: {exc}"
    record_activity(
        db,
        current_user,
        action="create_backup",
        entity_type="backup",
        summary=f'Membuat arsip backup "{summary["filename"]}" ({summary["file_count"]} file)',
    )
    return summary


@router.get("/{filename}/download")
def download_backup(filename: str) -> FileResponse:
    """Download a backup archive."""
    try:
        path = BackupService().resolve_backup_path(filename)
    except BackupError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="File backup tidak ditemukan.") from exc
    return FileResponse(path=path, media_type="application/zip", filename=path.name)


def _post_restore_drive_preserve_and_sync(db: Session, saved_token: dict | None) -> None:
    if saved_token is not None:
        current = db.get(SystemSetting, GDRIVE_TOKEN_SETTING_KEY)
        if not current:
            db.add(SystemSetting(key=GDRIVE_TOKEN_SETTING_KEY, value_json=saved_token))
            db.commit()
    try:
        gdrive = GoogleDriveService(db=db)
        st = gdrive.get_status()
        if st.enabled and st.authenticated:
            sync_all_unsynced_assets_to_drive(db, gdrive=gdrive)
    except Exception:
        logger.exception("Post-restore auto-sync to Google Drive failed")


@router.post("/{filename}/restore")
def restore_existing_backup(
    filename: str,
    payload: RestoreBackupRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> dict:
    """Restore database (and optionally files) from a stored backup. Requires typed confirmation."""
    _require_confirmation(payload.confirm_text)
    service = BackupService()
    token_row = db.get(SystemSetting, GDRIVE_TOKEN_SETTING_KEY)
    saved_token = dict(token_row.value_json) if token_row and isinstance(token_row.value_json, dict) else None
    try:
        path = service.resolve_backup_path(filename)
        result = service.restore_backup(db, path, restore_files=payload.restore_files)
        _post_restore_drive_preserve_and_sync(db, saved_token)
        record_activity(
            db,
            current_user,
            action="restore_backup",
            entity_type="backup",
            summary=f'Melakukan restore database dari "{filename}"',
        )
        return result
    except BackupError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="File backup tidak ditemukan.") from exc


@router.post("/restore-upload")
async def restore_uploaded_backup(
    file: UploadFile = File(...),
    confirm_text: str = Form(""),
    restore_files: bool = Form(True),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> dict:
    """Upload a backup ZIP from disk (e.g. downloaded from Google Drive) and restore it."""
    _require_confirmation(confirm_text)
    service = BackupService()
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="File backup kosong.")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    stored_name = f"uploaded_{stamp}_{sanitize_filename(file.filename or 'backup.zip')}"
    if not stored_name.lower().endswith(".zip"):
        stored_name += ".zip"
    stored_path = service.backups_dir / stored_name
    stored_path.write_bytes(content)

    token_row = db.get(SystemSetting, GDRIVE_TOKEN_SETTING_KEY)
    saved_token = dict(token_row.value_json) if token_row and isinstance(token_row.value_json, dict) else None
    try:
        result = service.restore_backup(db, stored_path, restore_files=restore_files)
        _post_restore_drive_preserve_and_sync(db, saved_token)
        record_activity(
            db,
            current_user,
            action="restore_backup_upload",
            entity_type="backup",
            summary=f'Melakukan restore dari file unggahan "{file.filename}"',
        )
        return result
    except BackupError as exc:
        stored_path.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.delete("/{filename}", status_code=204)
def delete_backup(filename: str) -> None:
    """Delete a local backup archive."""
    try:
        path = BackupService().resolve_backup_path(filename)
    except BackupError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="File backup tidak ditemukan.") from exc
    path.unlink()
