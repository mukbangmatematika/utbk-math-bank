"""Source document and source file models for original UTBK scans and PDFs."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class SourceDocument(Base):
    """Represents an uploaded source batch, PDF document, or scanned exam paper."""

    __tablename__ = "source_documents"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    year: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("categories.id", ondelete="SET NULL"), nullable=True
    )
    source_type: Mapped[str] = mapped_column(String(40), nullable=False)  # pdf | image_batch | single_image
    upload_status: Mapped[str] = mapped_column(
        String(40), default="uploaded", nullable=False, index=True
    )  # uploaded | processing | ready_for_ocr | ocr_queued | completed | failed
    total_pages: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    gdrive_folder_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    files: Mapped[list["SourceFile"]] = relationship(
        back_populates="document", cascade="all, delete-orphan", order_by="SourceFile.page_number"
    )


class SourceFile(Base):
    """Individual image or extracted PDF page linked to a SourceDocument."""

    __tablename__ = "source_files"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("source_documents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_role: Mapped[str] = mapped_column(
        String(32), default="page_image", nullable=False
    )  # original_pdf | original_image | page_image
    page_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    local_path: Mapped[str] = mapped_column(String(500), nullable=False)
    thumbnail_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    gdrive_file_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    gdrive_web_link: Mapped[str | None] = mapped_column(String(500), nullable=True)
    storage_backend: Mapped[str] = mapped_column(
        String(32), default="local", nullable=False
    )  # local | gdrive_synced
    extraction_status: Mapped[str] = mapped_column(
        String(40), default="pending_ocr", nullable=False, index=True
    )  # pending_ocr | ocr_processing | ocr_done | ocr_failed | skipped
    ocr_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    document: Mapped["SourceDocument"] = relationship(back_populates="files")
