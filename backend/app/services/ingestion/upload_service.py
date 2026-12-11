"""Upload & PDF page extraction service for JPG, PNG, image batches, and PDFs."""

from pathlib import Path
import uuid

import pymupdf
from fastapi import HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.models.category import Category
from app.models.document import SourceDocument, SourceFile
from app.services.storage.gdrive import GoogleDriveService
from app.services.storage.local_store import LocalStorageService, compute_sha256, sanitize_filename

ALLOWED_IMAGE_MIMES = {"image/jpeg", "image/png", "image/webp"}
ALLOWED_PDF_MIMES = {"application/pdf"}
PDF_RENDER_DPI = 250


def _infer_mime(upload: UploadFile) -> str:
    content_type = (upload.content_type or "").lower()
    suffix = Path(upload.filename or "").suffix.lower()
    if content_type in ALLOWED_IMAGE_MIMES | ALLOWED_PDF_MIMES:
        return content_type
    if suffix in {".jpg", ".jpeg"}:
        return "image/jpeg"
    if suffix == ".png":
        return "image/png"
    if suffix == ".webp":
        return "image/webp"
    if suffix == ".pdf":
        return "application/pdf"
    raise HTTPException(
        status_code=400,
        detail=f"Unsupported file type for '{upload.filename}'. Allowed: JPG, PNG, WEBP, PDF.",
    )


class UploadIngestionService:
    """Processes uploaded images and PDFs into tracked SourceDocuments & SourceFiles."""

    def __init__(
        self,
        local_store: LocalStorageService | None = None,
        gdrive_service: GoogleDriveService | None = None,
    ) -> None:
        self.local_store = local_store or LocalStorageService()
        self.gdrive = gdrive_service or GoogleDriveService()

    def _maybe_upload_to_drive(self, path: Path, mime_type: str, target_name: str) -> tuple[str | None, str | None, str]:
        status = self.gdrive.get_status()
        if not (status.enabled and status.authenticated):
            return None, None, "local"
        try:
            result = self.gdrive.upload_file(
                local_path=path,
                mime_type=mime_type,
                subfolder="01_Original_Sources",
                target_name=target_name,
            )
            return result["file_id"], result["web_view_link"], "gdrive_synced"
        except Exception:
            return None, None, "local"

    async def ingest_upload(
        self,
        db: Session,
        files: list[UploadFile],
        title: str,
        year: int | None = None,
        category_id: uuid.UUID | None = None,
        notes: str | None = None,
    ) -> SourceDocument:
        """Persist uploaded files, split PDFs into 250-DPI PNG pages, and optionally sync to Drive."""
        if getattr(self.gdrive, "_db", None) is None:
            self.gdrive._db = db
        if not files:
            raise HTTPException(status_code=400, detail="At least one file is required.")

        if category_id is not None and db.get(Category, category_id) is None:
            raise HTTPException(status_code=404, detail="Selected category does not exist.")

        classified: list[tuple[UploadFile, str, bytes]] = []
        for f in files:
            mime = _infer_mime(f)
            content = await f.read()
            if not content:
                raise HTTPException(status_code=400, detail=f"Uploaded file '{f.filename}' is empty.")
            classified.append((f, mime, content))

        has_pdf = any(mime == "application/pdf" for _, mime, _ in classified)
        if has_pdf and len(classified) > 1:
            raise HTTPException(
                status_code=400,
                detail="Upload one PDF at a time, or upload multiple images together as a batch.",
            )

        source_type = "pdf" if has_pdf else ("image_batch" if len(classified) > 1 else "single_image")

        doc = SourceDocument(
            title=title.strip() or sanitize_filename(classified[0][0].filename or "Untitled Upload"),
            year=year,
            category_id=category_id,
            source_type=source_type,
            upload_status="ready_for_ocr",
            total_pages=0,
            notes=notes,
        )
        db.add(doc)
        db.flush()

        created_files: list[SourceFile] = []

        if has_pdf:
            upload_file, mime, content = classified[0]
            orig_name = upload_file.filename or "document.pdf"
            stored_pdf_name = sanitize_filename(orig_name)
            pdf_path = self.local_store.save_bytes("originals", doc.id, stored_pdf_name, content)
            pdf_hash = compute_sha256(content)
            drive_id, drive_link, backend_label = self._maybe_upload_to_drive(
                pdf_path, mime, f"{doc.id}_{stored_pdf_name}"
            )

            created_files.append(
                SourceFile(
                    document_id=doc.id,
                    original_filename=orig_name,
                    stored_filename=stored_pdf_name,
                    file_role="original_pdf",
                    page_number=0,
                    mime_type=mime,
                    file_size_bytes=len(content),
                    sha256_hash=pdf_hash,
                    local_path=str(pdf_path),
                    thumbnail_path=None,
                    gdrive_file_id=drive_id,
                    gdrive_web_link=drive_link,
                    storage_backend=backend_label,
                    extraction_status="skipped",
                )
            )

            pdf_doc = pymupdf.open(stream=content, filetype="pdf")
            try:
                if pdf_doc.page_count == 0:
                    raise HTTPException(status_code=400, detail="PDF contains zero pages.")
                zoom = PDF_RENDER_DPI / 72.0
                matrix = pymupdf.Matrix(zoom, zoom)

                for page_idx in range(pdf_doc.page_count):
                    page = pdf_doc.load_page(page_idx)
                    pix = page.get_pixmap(matrix=matrix, alpha=False)
                    png_bytes = pix.tobytes("png")
                    page_num = page_idx + 1
                    page_filename = f"page_{page_num:03d}.png"
                    page_path = self.local_store.save_bytes("pages", doc.id, page_filename, png_bytes)
                    thumb_path = self.local_store.create_thumbnail(page_path, doc.id, page_filename)

                    created_files.append(
                        SourceFile(
                            document_id=doc.id,
                            original_filename=f"{Path(orig_name).stem}_page_{page_num}.png",
                            stored_filename=page_filename,
                            file_role="page_image",
                            page_number=page_num,
                            mime_type="image/png",
                            file_size_bytes=len(png_bytes),
                            sha256_hash=compute_sha256(png_bytes),
                            local_path=str(page_path),
                            thumbnail_path=str(thumb_path) if thumb_path else None,
                            gdrive_file_id=None,
                            gdrive_web_link=None,
                            storage_backend="local",
                            extraction_status="pending_ocr",
                        )
                    )
                doc.total_pages = pdf_doc.page_count
            finally:
                pdf_doc.close()
        else:
            for idx, (upload_file, mime, content) in enumerate(classified, start=1):
                orig_name = upload_file.filename or f"image_{idx}.png"
                stored_name = f"{idx:03d}_{sanitize_filename(orig_name)}"
                img_path = self.local_store.save_bytes("originals", doc.id, stored_name, content)
                thumb_path = self.local_store.create_thumbnail(img_path, doc.id, stored_name)
                drive_id, drive_link, backend_label = self._maybe_upload_to_drive(
                    img_path, mime, f"{doc.id}_{stored_name}"
                )

                created_files.append(
                    SourceFile(
                        document_id=doc.id,
                        original_filename=orig_name,
                        stored_filename=stored_name,
                        file_role="original_image",
                        page_number=idx,
                        mime_type=mime,
                        file_size_bytes=len(content),
                        sha256_hash=compute_sha256(content),
                        local_path=str(img_path),
                        thumbnail_path=str(thumb_path) if thumb_path else None,
                        gdrive_file_id=drive_id,
                        gdrive_web_link=drive_link,
                        storage_backend=backend_label,
                        extraction_status="pending_ocr",
                    )
                )
            doc.total_pages = len(classified)

        db.add_all(created_files)
        db.commit()
        db.refresh(doc)
        return doc
