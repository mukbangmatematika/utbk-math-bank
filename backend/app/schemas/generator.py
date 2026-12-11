"""Pydantic schemas for Module D AI Modified Question Generator & Modified Question Library."""

from datetime import datetime
from typing import Literal
import uuid

from pydantic import BaseModel, ConfigDict, Field


class GeneratorQueryRequest(BaseModel):
    category_id: uuid.UUID | None = None
    topic: str | None = None
    subtopic: str | None = None
    count: int = Field(default=3, ge=1, le=10)
    difficulty: Literal["easy", "medium", "hard", "hots"] = "medium"
    question_type: Literal["mcq_5", "mcq_complex", "short_answer", "statement_comparison"] = "mcq_5"
    include_solutions: bool = True
    include_answer_keys: bool = True
    reference_year: int | None = None
    reference_document_id: uuid.UUID | None = None
    extra_instructions: str | None = None
    explicit_model: str | None = None


class ReferenceExampleOut(BaseModel):
    id: str
    question_code: str
    year: int | None
    topic: str | None
    difficulty: str
    question_latex: str
    relevance_score: float


class RetrievalBundleResponse(BaseModel):
    references: list[ReferenceExampleOut]
    system_prompt: str
    user_prompt: str


class ImportedModifiedQuestionItem(BaseModel):
    question_latex: str = Field(min_length=5)
    options: dict[str, str] = Field(default_factory=dict)
    correct_answer: str | None = None
    solution_latex: str | None = None
    verification_expression: str | None = None
    topic: str | None = None
    subtopic: str | None = None
    difficulty: Literal["easy", "medium", "hard", "hots"] = "medium"
    question_type: str = "mcq_5"
    concept_analysis: str | None = None


class ImportModifiedQuestionsRequest(BaseModel):
    questions: list[ImportedModifiedQuestionItem] = Field(min_length=1)
    reference_question_ids: list[uuid.UUID] = Field(default_factory=list)
    category_id: uuid.UUID | None = None
    topic: str | None = None
    subtopic: str | None = None
    difficulty: Literal["easy", "medium", "hard", "hots"] = "medium"
    question_type: str = "mcq_5"
    model_used: str = "antigravity-agent"


class ModifiedReferenceLinkOut(BaseModel):
    original_question_id: uuid.UUID
    original_question_code: str | None = None
    original_year: int | None = None
    original_topic: str | None = None
    similarity_score: float | None = None


class ModifiedQuestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    question_code: str
    category_id: uuid.UUID | None
    subject: str
    topic: str | None
    subtopic: str | None
    question_type: str
    difficulty: str
    question_latex: str
    options_json: dict | None
    correct_answer: str | None
    solution_latex: str | None
    verification_status: str
    verification_notes: str | None
    status: str
    generation_params_json: dict | None
    model_used: str | None
    is_archived: bool
    created_at: datetime
    updated_at: datetime
    reference_links: list[ModifiedReferenceLinkOut] = []


class ModifiedQuestionUpdate(BaseModel):
    question_latex: str | None = None
    options_json: dict[str, str] | None = None
    correct_answer: str | None = None
    solution_latex: str | None = None
    topic: str | None = None
    subtopic: str | None = None
    difficulty: Literal["easy", "medium", "hard", "hots"] | None = None
    verification_expression: str | None = None


class ModifiedDecisionRequest(BaseModel):
    action: Literal["approve", "reject", "pending_review", "archive"]


class BulkModifiedDecisionRequest(BaseModel):
    question_ids: list[uuid.UUID] = Field(min_length=1)
    action: Literal["approve", "reject", "pending_review", "archive"]
