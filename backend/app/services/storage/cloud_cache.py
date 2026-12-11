"""On-demand local cache recovery from Google Drive (and PDF re-rendering) for ephemeral cloud disks."""

import logging
from pathlib import Path
import re

import pymupdf
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.document import SourceFile
from app.models.question import QuestionImage
from app.models.system import ExportDocument
from app.services.storage.gdrive import GoogleDriveService
from app.services.storage.local_store import LocalStorageService

logger = logging.getLogger("utbk.cloud_cache")
PDF_RENDER_DPI = 250


def _try_drive_download(gdrive: GoogleDriveService, file_id: str, dest: Path) -> bool:
    try:
        status = gdrive.get_status()
        if not (status.enabled and status.authenticated):
            return False
        gdrive.download_file(file_id, dest)
        return dest.exists()
    except Exception as exc:
        logger.warning("Failed to download Google Drive file %s: %s", file_id, exc)
        return False


def _render_pdf_page(pdf_path: Path, page_number: int, dest_png: Path) -> bool:
    if not pdf_path.exists() or page_number < 1:
        return False
    doc = None
    try:
        doc = pymupdf.open(str(pdf_path))
        page_idx = page_number - 1
        if page_idx < 0 or page_idx >= doc.page_count:
            return False
        zoom = PDF_RENDER_DPI / 72.0
        pix = doc.load_page(page_idx).get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
        dest_png.parent.mkdir(parents=True, exist_ok=True)
        dest_png.write_bytes(pix.tobytes("png"))
        return dest_png.exists()
    except Exception as exc:
        logger.warning("Failed to re-render page %s from %s: %s", page_number, pdf_path, exc)
        return False
    finally:
        if doc is not None:
            doc.close()


def ensure_source_file_local(
    db: Session,
    source_file: SourceFile,
    local_store: LocalStorageService,
    thumbnail: bool = False,
    gdrive: GoogleDriveService | None = None,
) -> Path | None:
    """Return an existing local path for a SourceFile, recovering from Drive/PDF if ephemeral disk reset."""
    if thumbnail and source_file.thumbnail_path:
        thumb_path = local_store.resolve_safe_path(source_file.thumbnail_path)
        if thumb_path.exists():
            return thumb_path

    full_path = local_store.resolve_safe_path(source_file.local_path)
    if not full_path.exists():
        drive = gdrive or GoogleDriveService(db=db)
        if source_file.gdrive_file_id:
            _try_drive_download(drive, source_file.gdrive_file_id, full_path)

        if not full_path.exists() and source_file.file_role == "page_image":
            orig_pdf = db.scalar(
                select(SourceFile).where(
                    SourceFile.document_id == source_file.document_id,
                    SourceFile.file_role == "original_pdf",
                )
            )
            if orig_pdf:
                pdf_path = local_store.resolve_safe_path(orig_pdf.local_path)
                if not pdf_path.exists() and orig_pdf.gdrive_file_id:
                    _try_drive_download(drive, orig_pdf.gdrive_file_id, pdf_path)
                if pdf_path.exists():
                    _render_pdf_page(pdf_path, source_file.page_number, full_path)

    if not full_path.exists():
        return None

    if thumbnail:
        try:
            regen = local_store.create_thumbnail(
                full_path, source_file.document_id, source_file.stored_filename
            )
            if regen and regen.exists():
                return regen
        except Exception as exc:
            logger.warning("Thumbnail regeneration failed for %s: %s", source_file.id, exc)
    return full_path


def ensure_question_image_local(
    db: Session,
    img: QuestionImage,
    local_store: LocalStorageService,
    gdrive: GoogleDriveService | None = None,
) -> Path | None:
    """Return an existing local path for a QuestionImage, recovering from Drive or SourceFile."""
    target = local_store.resolve_safe_path(img.local_path)
    if target.exists():
        return target

    drive = gdrive or GoogleDriveService(db=db)
    if img.gdrive_file_id and _try_drive_download(drive, img.gdrive_file_id, target):
        return target

    if img.image_role == "source_scan" and img.source_file_id:
        sf = db.get(SourceFile, img.source_file_id)
        if sf:
            recovered = ensure_source_file_local(db, sf, local_store, thumbnail=False, gdrive=drive)
            if recovered and recovered.exists():
                return recovered

    return target if target.exists() else None


def ensure_export_file_local(
    doc: ExportDocument,
    fmt: str,
    local_store: LocalStorageService,
    gdrive: GoogleDriveService | None = None,
    db: Session | None = None,
) -> Path | None:
    """Return an existing local .tex/.pdf export path, recovering from Google Drive if needed."""
    is_tex = fmt == "tex"
    stored_path = doc.tex_local_path if is_tex else doc.pdf_local_path
    drive_id = doc.tex_gdrive_file_id if is_tex else doc.pdf_gdrive_file_id

    target: Path | None = None
    if stored_path:
        target = local_store.resolve_safe_path(stored_path)
        if target.exists():
            return target

    if not drive_id:
        return None

    if target is None:
        slug = re.sub(r"[^a-z0-9]+", "_", (doc.title or "utbk_module").lower()).strip("_") or "utbk_module"
        ext = "tex" if is_tex else "pdf"
        target = local_store.resolve_safe_path(f"exports/{doc.id}/{slug}_{doc.output_mode}.{ext}")

    drive = gdrive or GoogleDriveService(db=db)
    if _try_drive_download(drive, drive_id, target):
        return target
    return None
