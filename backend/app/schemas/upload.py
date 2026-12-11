"""Pydantic schemas for SourceDocument and SourceFile uploads."""

from datetime import datetime
import uuid

from pydantic import BaseModel, ConfigDict


class SourceFileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    document_id: uuid.UUID
    original_filename: str
    stored_filename: str
    file_role: str
    page_number: int
    mime_type: str
    file_size_bytes: int
    sha256_hash: str
    storage_backend: str
    gdrive_file_id: str | None
    gdrive_web_link: str | None
    extraction_status: str
    ocr_error: str | None
    created_at: datetime


class SourceDocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    year: int | None
    category_id: uuid.UUID | None
    source_type: str
    upload_status: str
    total_pages: int
    notes: str | None
    gdrive_folder_id: str | None
    created_at: datetime
    updated_at: datetime
    files: list[SourceFileOut] = []


class SourceDocumentUpdate(BaseModel):
    title: str | None = None
    year: int | None = None
    category_id: uuid.UUID | None = None
    notes: str | None = None
    sync_to_questions: bool = True
