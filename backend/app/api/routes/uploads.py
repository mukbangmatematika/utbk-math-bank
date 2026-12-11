"""Upload, document listing, and image preview routes for Module A Phase 1."""

from datetime import datetime, timezone
from pathlib import Path
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.security import require_user
from app.models.category import Category
from app.models.document import SourceDocument, SourceFile
from app.models.question import OriginalQuestion
from app.models.user import User
from app.schemas.upload import SourceDocumentOut, SourceDocumentUpdate
from app.services.activity import record_activity
from app.services.ingestion.upload_service import UploadIngestionService
from app.services.storage.cloud_cache import ensure_source_file_local
from app.services.storage.local_store import LocalStorageService

router = APIRouter(prefix="/uploads", tags=["Uploads & Source Documents"])


@router.post("", response_model=SourceDocumentOut, status_code=201)
async def upload_sources(
    files: list[UploadFile] = File(...),
    title: str = Form(""),
    year: int | None = Form(None),
    category_id: uuid.UUID | None = Form(None),
    notes: str | None = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_user),
) -> SourceDocument:
    """Upload JPG/PNG images, image batches, or a PDF document for digitization."""
    service = UploadIngestionService()
    doc = await service.ingest_upload(
        db=db,
        files=files,
        title=title,
        year=year,
        category_id=category_id,
        notes=notes,
    )
    record_activity(
        db,
        current_user,
        action="upload_document",
        entity_type="document",
        entity_id=doc.id,
        summary=f'Mengunggah dokumen "{doc.title}" ({doc.total_pages} halaman)',
    )
    return doc


@router.get("", response_model=list[SourceDocumentOut])
def list_uploads(limit: int = 50, db: Session = Depends(get_db)) -> list[SourceDocument]:
    """List active (non-trashed) uploaded source documents with their extracted page/image files."""
    stmt = (
        select(SourceDocument)
        .options(selectinload(SourceDocument.files))
        .where(SourceDocument.deleted_at.is_(None))
        .order_by(SourceDocument.created_at.desc())
        .limit(min(limit, 200))
    )
    return list(db.scalars(stmt).all())


@router.get("/{document_id}", response_model=SourceDocumentOut)
def get_upload(document_id: uuid.UUID, db: Session = Depends(get_db)) -> SourceDocument:
    """Retrieve details and page list for a single source document."""
    stmt = (
        select(SourceDocument)
        .options(selectinload(SourceDocument.files))
        .where(
            SourceDocument.id == document_id,
            SourceDocument.deleted_at.is_(None),
        )
    )
    doc = db.scalar(stmt)
    if not doc:
        raise HTTPException(status_code=404, detail="Source document not found.")
    return doc


@router.patch("/{document_id}", response_model=SourceDocumentOut)
def update_upload(
    document_id: uuid.UUID,
    payload: SourceDocumentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_user),
) -> SourceDocument:
    """Update SourceDocument metadata (title, year, category, notes) and optionally sync to extracted questions."""
    doc = db.scalar(
        select(SourceDocument)
        .options(selectinload(SourceDocument.files))
        .where(
            SourceDocument.id == document_id,
            SourceDocument.deleted_at.is_(None),
        )
        .execution_options(populate_existing=True)
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Source document not found.")

    data = payload.model_dump(exclude_unset=True, exclude={"sync_to_questions"})
    if "title" in data:
        cleaned_title = (data["title"] or "").strip()
        if not cleaned_title:
            raise HTTPException(status_code=400, detail="Judul dokumen tidak boleh kosong.")
        data["title"] = cleaned_title

    if "category_id" in data and data["category_id"] is not None:
        if db.get(Category, data["category_id"]) is None:
            raise HTTPException(status_code=404, detail="Kategori tidak ditemukan.")

    for field, value in data.items():
        setattr(doc, field, value)

    if payload.sync_to_questions:
        linked_questions = list(
            db.scalars(
                select(OriginalQuestion).where(OriginalQuestion.source_document_id == document_id)
            ).all()
        )
        for q in linked_questions:
            if "year" in data:
                q.year = doc.year
            if "category_id" in data and doc.category_id is not None:
                q.category_id = doc.category_id

    db.commit()
    reloaded = db.scalar(
        select(SourceDocument)
        .options(selectinload(SourceDocument.files))
        .where(SourceDocument.id == document_id)
        .execution_options(populate_existing=True)
    )
    record_activity(
        db,
        current_user,
        action="update_document",
        entity_type="document",
        entity_id=document_id,
        summary=f'Memperbarui metadata dokumen "{doc.title}"',
    )
    return reloaded


@router.delete("/{document_id}", status_code=204)
def delete_upload(
    document_id: uuid.UUID,
    force: bool = False,
    delete_questions: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_user),
) -> None:
    """Move a source document to Recycle Bin (soft delete, files kept on disk until permanent purge).

    Blocks deletion when active digitized questions still reference this document unless force=true.
    When force=true and delete_questions=true, also moves linked OriginalQuestion rows to Recycle Bin.
    """
    doc = db.scalar(
        select(SourceDocument)
        .options(selectinload(SourceDocument.files))
        .where(SourceDocument.id == document_id)
    )
    if not doc or doc.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Source document not found.")

    now = datetime.now(timezone.utc)
    if not force:
        linked_q = db.scalar(
            select(OriginalQuestion.id)
            .where(
                OriginalQuestion.source_document_id == document_id,
                OriginalQuestion.deleted_at.is_(None),
            )
            .limit(1)
        )
        if linked_q is not None:
            raise HTTPException(
                status_code=409,
                detail=(
                    "Dokumen sumber masih direferensikan oleh soal terdigitasi. "
                    "Arsipkan/hapus soal terkait terlebih dahulu atau kirim force=true."
                ),
            )
    elif delete_questions:
        linked_questions = list(
            db.scalars(
                select(OriginalQuestion).where(
                    OriginalQuestion.source_document_id == document_id,
                    OriginalQuestion.deleted_at.is_(None),
                )
            ).all()
        )
        for q in linked_questions:
            q.deleted_at = now

    doc.deleted_at = now
    db.commit()
    record_activity(
        db,
        current_user,
        action="trash_document",
        entity_type="document",
        entity_id=document_id,
        summary=f'Memindahkan dokumen "{doc.title}" ke Recycle Bin',
    )


@router.get("/files/{file_id}/image")
def get_source_file_image(
    file_id: uuid.UUID, thumbnail: bool = False, db: Session = Depends(get_db)
) -> FileResponse:
    """Serve a locally cached page image or thumbnail, recovering from Drive/PDF if needed."""
    source_file = db.get(SourceFile, file_id)
    if not source_file:
        raise HTTPException(status_code=404, detail="Source file not found.")

    local_store = LocalStorageService()
    resolved = ensure_source_file_local(db, source_file, local_store, thumbnail=thumbnail)
    if not resolved or not resolved.exists():
        raise HTTPException(status_code=404, detail="Cached file does not exist on disk.")

    media_type = "image/png" if (thumbnail and resolved.suffix.lower() == ".png") else source_file.mime_type
    return FileResponse(path=Path(resolved), media_type=media_type, filename=source_file.stored_filename)
