"""Exported LaTeX/PDF module documents and system tracking models."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import DateTime, Float, ForeignKey, Integer, JSON, String, Text, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

JSONVariant = JSON().with_variant(JSONB(), "postgresql")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ExportDocument(Base):
    """Represents a generated LaTeX/PDF module (Original UTBK or Modified Simulation)."""

    __tablename__ = "export_documents"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    module_type: Mapped[str] = mapped_column(
        String(40), nullable=False
    )  # original_module | modified_simulation | mixed_custom
    output_mode: Mapped[str] = mapped_column(
        String(40), default="questions_only", nullable=False
    )  # questions_only | answer_key | full_solutions
    config_json: Mapped[dict | None] = mapped_column(JSONVariant, nullable=True)
    tex_local_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    pdf_local_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    tex_gdrive_file_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    pdf_gdrive_file_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    compile_status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    items: Mapped[list["ExportDocumentItem"]] = relationship(
        back_populates="export_document", cascade="all, delete-orphan", order_by="ExportDocumentItem.sort_order"
    )


class ExportDocumentItem(Base):
    """Ordered question entry inside an ExportDocument."""

    __tablename__ = "export_document_items"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    export_document_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("export_documents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_source: Mapped[str] = mapped_column(String(24), nullable=False)  # original | modified
    question_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False)
    custom_number: Mapped[str | None] = mapped_column(String(16), nullable=True)

    export_document: Mapped["ExportDocument"] = relationship(back_populates="items")


class AIUsageLog(Base):
    """Tracks token usage, cost estimates, and API errors per AI call."""

    __tablename__ = "ai_usage_logs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    task_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(40), nullable=False)
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="success", nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class SystemSetting(Base):
    """Key-value persistent settings for model routing, budgets, and Drive folder IDs."""

    __tablename__ = "system_settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value_json: Mapped[dict] = mapped_column(JSONVariant, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )
