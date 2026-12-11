"""Google Drive OAuth 2.0 and document sync endpoints."""

from pathlib import Path
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_admin, require_user
from app.models.document import SourceDocument, SourceFile
from app.models.question import OriginalQuestion, QuestionImage
from app.models.system import ExportDocument
from app.schemas.dashboard import DriveStatusOut
from app.services.storage.gdrive import GoogleDriveService
from app.services.storage.local_store import LocalStorageService

router = APIRouter(prefix="/storage/gdrive", tags=["Storage & Google Drive"])


def sync_all_unsynced_assets_to_drive(
    db: Session, gdrive: GoogleDriveService | None = None
) -> dict[str, int]:
    """Upload all locally present SourceFiles, extracted QuestionImages, and Exports missing Drive IDs."""
    drive = gdrive or GoogleDriveService(db=db)
    status = drive.get_status()
    if not (status.enabled and status.authenticated):
        raise HTTPException(status_code=400, detail=status.message)

    local_store = LocalStorageService()
    synced_sources = 0
    synced_diagrams = 0
    synced_exports = 0

    source_files = list(
        db.scalars(
            select(SourceFile).where(
                SourceFile.gdrive_file_id.is_(None),
                SourceFile.file_role.in_(("original_pdf", "original_image")),
            )
        ).all()
    )
    for sf in source_files:
        try:
            file_path = local_store.resolve_safe_path(sf.local_path)
        except Exception:
            continue
        if not file_path.exists():
            continue
        uploaded = drive.upload_file(
            local_path=file_path,
            mime_type=sf.mime_type,
            subfolder="01_Original_Sources",
            target_name=f"{sf.document_id}_{sf.stored_filename}",
        )
        sf.gdrive_file_id = uploaded["file_id"]
        sf.gdrive_web_link = uploaded["web_view_link"]
        sf.storage_backend = "gdrive_synced"
        synced_sources += 1

    diagram_images = list(
        db.scalars(
            select(QuestionImage).where(
                QuestionImage.image_role == "extracted_diagram",
                QuestionImage.gdrive_file_id.is_(None),
            )
        ).all()
    )
    for img in diagram_images:
        try:
            img_path = local_store.resolve_safe_path(img.local_path)
        except Exception:
            continue
        if not img_path.exists():
            continue
        uploaded = drive.upload_file(
            local_path=img_path,
            mime_type="image/png",
            subfolder="02_Extracted_Figures",
            target_name=f"{img.question_id}_{img.figure_label or 'fig'}_{img_path.name}",
        )
        img.gdrive_file_id = uploaded["file_id"]
        synced_diagrams += 1

    exports = list(db.scalars(select(ExportDocument)).all())
    for exp in exports:
        if exp.tex_local_path and not exp.tex_gdrive_file_id:
            try:
                tex_path = local_store.resolve_safe_path(exp.tex_local_path)
                if tex_path.exists():
                    tex_up = drive.upload_file(
                        tex_path, "application/x-tex", subfolder="03_Exported_Modules"
                    )
                    exp.tex_gdrive_file_id = tex_up["file_id"]
                    synced_exports += 1
            except Exception:
                pass
        if exp.pdf_local_path and not exp.pdf_gdrive_file_id:
            try:
                pdf_path = local_store.resolve_safe_path(exp.pdf_local_path)
                if pdf_path.exists():
                    pdf_up = drive.upload_file(
                        pdf_path, "application/pdf", subfolder="03_Exported_Modules"
                    )
                    exp.pdf_gdrive_file_id = pdf_up["file_id"]
                    synced_exports += 1
            except Exception:
                pass

    db.commit()
    return {
        "synced_source_files": synced_sources,
        "synced_diagrams": synced_diagrams,
        "synced_exports": synced_exports,
        "total_synced": synced_sources + synced_diagrams + synced_exports,
    }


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
    """Upload unsynced original files and linked extracted diagrams for a document to Google Drive."""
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

    linked_q_ids = list(
        db.scalars(
            select(OriginalQuestion.id).where(OriginalQuestion.source_document_id == document_id)
        ).all()
    )
    if linked_q_ids:
        diagrams = list(
            db.scalars(
                select(QuestionImage).where(
                    QuestionImage.question_id.in_(linked_q_ids),
                    QuestionImage.image_role == "extracted_diagram",
                    QuestionImage.gdrive_file_id.is_(None),
                )
            ).all()
        )
        for img in diagrams:
            img_path = local_store.resolve_safe_path(img.local_path)
            if not img_path.exists():
                continue
            uploaded = gdrive.upload_file(
                local_path=img_path,
                mime_type="image/png",
                subfolder="02_Extracted_Figures",
                target_name=f"{img.question_id}_{img.figure_label or 'fig'}_{img_path.name}",
            )
            img.gdrive_file_id = uploaded["file_id"]
            synced_count += 1

    db.commit()
    return {"synced_files": synced_count}


@router.post("/sync-all", dependencies=[Depends(require_user)])
def sync_all_to_drive(db: Session = Depends(get_db)) -> dict[str, int]:
    """Upload all locally present unsynced sources, diagrams, and exports to Google Drive."""
    return sync_all_unsynced_assets_to_drive(db)


@router.post("/upload-asset", dependencies=[Depends(require_admin)])
async def upload_missing_asset(
    asset_type: str = Form(...),
    asset_id: uuid.UUID = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Rehydrate an existing SourceFile or QuestionImage binary into local cache and Google Drive."""
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded asset file is empty.")

    local_store = LocalStorageService()
    gdrive = GoogleDriveService(db=db)
    status = gdrive.get_status()
    drive_ready = status.enabled and status.authenticated

    if asset_type == "source_file":
        sf = db.get(SourceFile, asset_id)
        if not sf:
            raise HTTPException(status_code=404, detail="SourceFile not found.")
        target = local_store.resolve_safe_path(sf.local_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        if drive_ready:
            uploaded = gdrive.upload_file(
                local_path=target,
                mime_type=sf.mime_type,
                subfolder="01_Original_Sources",
                target_name=f"{sf.document_id}_{sf.stored_filename}",
            )
            sf.gdrive_file_id = uploaded["file_id"]
            sf.gdrive_web_link = uploaded["web_view_link"]
            sf.storage_backend = "gdrive_synced"
        db.commit()
        return {
            "asset_type": asset_type,
            "asset_id": str(sf.id),
            "gdrive_file_id": sf.gdrive_file_id,
            "saved_local": True,
        }

    if asset_type == "question_image":
        img = db.get(QuestionImage, asset_id)
        if not img:
            raise HTTPException(status_code=404, detail="QuestionImage not found.")
        target = local_store.resolve_safe_path(img.local_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        if drive_ready:
            subfolder = "02_Extracted_Figures" if img.image_role == "extracted_diagram" else "01_Original_Sources"
            uploaded = gdrive.upload_file(
                local_path=target,
                mime_type="image/png",
                subfolder=subfolder,
                target_name=f"{img.question_id}_{img.figure_label or 'fig'}_{target.name}",
            )
            img.gdrive_file_id = uploaded["file_id"]
        db.commit()
        return {
            "asset_type": asset_type,
            "asset_id": str(img.id),
            "gdrive_file_id": img.gdrive_file_id,
            "saved_local": True,
        }

    raise HTTPException(status_code=400, detail="asset_type must be 'source_file' or 'question_image'.")
