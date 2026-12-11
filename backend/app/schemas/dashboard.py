"""Pydantic schemas for Google Drive status, health checks, and dashboard summary."""

from datetime import datetime
import uuid

from pydantic import BaseModel


class DriveStatusOut(BaseModel):
    enabled: bool
    client_secrets_present: bool
    token_present: bool
    authenticated: bool
    account_email: str | None
    status_label: str
    message: str


class HealthOut(BaseModel):
    status: str
    app_name: str
    database_dialect: str
    database_connected: bool
    gemini_api_configured: bool
    google_drive: DriveStatusOut


class SectionCount(BaseModel):
    category_id: uuid.UUID
    category_name: str
    count: int


class YearCount(BaseModel):
    year: int | None
    count: int


class RecentUploadItem(BaseModel):
    id: uuid.UUID
    title: str
    source_type: str
    total_pages: int
    upload_status: str
    year: int | None
    created_at: datetime


class RecentExportItem(BaseModel):
    id: uuid.UUID
    title: str
    module_type: str
    compile_status: str
    created_at: datetime


class DashboardSummaryOut(BaseModel):
    total_original_questions: int
    total_approved_questions: int
    pending_reviews: int
    needs_correction: int
    total_modified_questions: int
    total_source_documents: int
    total_source_pages_pending_ocr: int
    questions_by_section: list[SectionCount]
    questions_by_year: list[YearCount]
    recent_uploads: list[RecentUploadItem]
    recent_exports: list[RecentExportItem]
