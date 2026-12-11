"""Original and Modified UTBK question models with strict provenance separation."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

JSONVariant = JSON().with_variant(JSONB(), "postgresql")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class OriginalQuestion(Base):
    """Digitized original UTBK/SNBT question stored separately from AI-modified questions."""

    __tablename__ = "original_questions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    question_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    source_document_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("source_documents.id", ondelete="SET NULL"), nullable=True, index=True
    )
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True
    )
    year: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    subject: Mapped[str] = mapped_column(String(120), default="Matematika", nullable=False)
    topic: Mapped[str | None] = mapped_column(String(150), nullable=True, index=True)
    subtopic: Mapped[str | None] = mapped_column(String(150), nullable=True)
    question_number: Mapped[str | None] = mapped_column(String(32), nullable=True)
    question_type: Mapped[str] = mapped_column(
        String(40), default="mcq_5", nullable=False
    )  # mcq_5 | mcq_complex | short_answer | statement_comparison
    question_latex: Mapped[str] = mapped_column(Text, default="", nullable=False)
    options_json: Mapped[dict | None] = mapped_column(JSONVariant, nullable=True)
    correct_answer: Mapped[str | None] = mapped_column(String(64), nullable=True)
    solution_latex: Mapped[str | None] = mapped_column(Text, nullable=True)
    difficulty: Mapped[str] = mapped_column(
        String(32), default="medium", nullable=False, index=True
    )  # easy | medium | hard | hots
    status: Mapped[str] = mapped_column(
        String(32), default="pending_review", nullable=False, index=True
    )  # pending_review | approved | needs_correction | archived
    tags_json: Mapped[list | None] = mapped_column(JSONVariant, nullable=True)
    has_diagram: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    ocr_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    ocr_model_used: Mapped[str | None] = mapped_column(String(100), nullable=True)
    raw_ai_response: Mapped[dict | None] = mapped_column(JSONVariant, nullable=True)
    embedding_json: Mapped[list | None] = mapped_column(JSONVariant, nullable=True)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    images: Mapped[list["QuestionImage"]] = relationship(
        back_populates="question", cascade="all, delete-orphan", order_by="QuestionImage.sort_order"
    )
    versions: Mapped[list["QuestionVersion"]] = relationship(
        back_populates="question", cascade="all, delete-orphan", order_by="QuestionVersion.version_number.desc()"
    )


class QuestionImage(Base):
    """Links an OriginalQuestion to one or more source scans or extracted diagrams."""

    __tablename__ = "question_images"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    question_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("original_questions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_file_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("source_files.id", ondelete="SET NULL"), nullable=True
    )
    image_role: Mapped[str] = mapped_column(
        String(32), default="source_scan", nullable=False
    )  # source_scan | extracted_diagram
    figure_label: Mapped[str | None] = mapped_column(String(64), nullable=True)
    local_path: Mapped[str] = mapped_column(String(500), nullable=False)
    gdrive_file_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    question: Mapped["OriginalQuestion"] = relationship(back_populates="images")


class QuestionVersion(Base):
    """Audit snapshot whenever an OriginalQuestion is edited or reviewed."""

    __tablename__ = "question_versions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    question_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("original_questions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    snapshot_json: Mapped[dict] = mapped_column(JSONVariant, nullable=False)
    change_note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    question: Mapped["OriginalQuestion"] = relationship(back_populates="versions")


class ModifiedQuestion(Base):
    """AI-generated UTBK-style modified questions stored separately from OriginalQuestion."""

    __tablename__ = "modified_questions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    question_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True
    )
    subject: Mapped[str] = mapped_column(String(120), default="Matematika", nullable=False)
    topic: Mapped[str | None] = mapped_column(String(150), nullable=True, index=True)
    subtopic: Mapped[str | None] = mapped_column(String(150), nullable=True)
    question_type: Mapped[str] = mapped_column(String(40), default="mcq_5", nullable=False)
    difficulty: Mapped[str] = mapped_column(String(32), default="medium", nullable=False)
    question_latex: Mapped[str] = mapped_column(Text, nullable=False)
    options_json: Mapped[dict | None] = mapped_column(JSONVariant, nullable=True)
    correct_answer: Mapped[str | None] = mapped_column(String(64), nullable=True)
    solution_latex: Mapped[str | None] = mapped_column(Text, nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(32), default="unverified", nullable=False
    )  # verified | flagged_uncertain | unverified
    verification_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), default="pending_review", nullable=False, index=True
    )  # pending_review | approved | rejected | archived
    generation_params_json: Mapped[dict | None] = mapped_column(JSONVariant, nullable=True)
    model_used: Mapped[str | None] = mapped_column(String(100), nullable=True)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    references: Mapped[list["ModifiedQuestionReference"]] = relationship(
        back_populates="modified_question", cascade="all, delete-orphan"
    )


class ModifiedQuestionReference(Base):
    """Provenance link showing which OriginalQuestions inspired a ModifiedQuestion."""

    __tablename__ = "modified_question_references"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    modified_question_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("modified_questions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    original_question_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("original_questions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    similarity_score: Mapped[float | None] = mapped_column(Float, nullable=True)

    modified_question: Mapped["ModifiedQuestion"] = relationship(back_populates="references")
