"""Pydantic schemas for Module B LaTeX Review Editor & Approval Workflow."""

from datetime import datetime
from typing import Literal
import uuid

from pydantic import BaseModel, ConfigDict, Field


class QuestionImageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    question_id: uuid.UUID
    source_file_id: uuid.UUID | None
    image_role: str
    figure_label: str | None
    sort_order: int
    created_at: datetime


class QuestionVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    version_number: int
    snapshot_json: dict
    change_note: str | None
    created_at: datetime


class ReviewQuestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    question_code: str
    source_document_id: uuid.UUID | None
    category_id: uuid.UUID | None
    year: int | None
    subject: str
    topic: str | None
    subtopic: str | None
    question_number: str | None
    question_type: str
    question_latex: str
    options_json: dict | None
    correct_answer: str | None
    solution_latex: str | None
    difficulty: str
    status: str
    tags_json: list | None
    has_diagram: bool
    ocr_confidence: float | None
    ocr_model_used: str | None
    is_archived: bool
    created_at: datetime
    updated_at: datetime
    images: list[QuestionImageOut] = []
    versions: list[QuestionVersionOut] = []


class ReviewDraftUpdate(BaseModel):
    category_id: uuid.UUID | None = None
    year: int | None = None
    subject: str | None = None
    topic: str | None = None
    subtopic: str | None = None
    question_number: str | None = None
    question_type: str | None = None
    question_latex: str | None = None
    options_json: dict[str, str] | None = None
    correct_answer: str | None = None
    solution_latex: str | None = None
    difficulty: Literal["easy", "medium", "hard", "hots"] | None = None
    tags_json: list[str] | None = None
    change_note: str | None = Field(default=None, max_length=255)
    expected_updated_at: datetime | None = None


class ReviewDecisionRequest(BaseModel):
    action: Literal["approve", "reject", "draft"]
    updates: ReviewDraftUpdate | None = None
    reason: str | None = Field(default=None, max_length=255)


class ReprocessQuestionRequest(BaseModel):
    model_tier: Literal["economical", "high_accuracy"] = "high_accuracy"
    explicit_model: str | None = None


class BulkReviewDecisionRequest(BaseModel):
    question_ids: list[uuid.UUID] = Field(min_length=1)
    action: Literal["approve", "reject", "pending_review", "archive"]
    reason: str | None = Field(default=None, max_length=255)


class ReviewQueueResponse(BaseModel):
    counts: dict[str, int]
    items: list[ReviewQuestionOut]
