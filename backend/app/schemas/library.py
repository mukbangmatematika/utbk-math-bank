"""Pydantic schemas for Module C Original UTBK Question Library."""

from typing import Literal
import uuid

from pydantic import BaseModel, Field

from app.schemas.review import ReviewQuestionOut


class LibraryListResponse(BaseModel):
    total: int
    available_years: list[int]
    available_topics: list[str]
    available_subtopics: list[str] = []
    items: list[ReviewQuestionOut]


class DirectQuestionCreate(BaseModel):
    question_latex: str = Field(min_length=3)
    options_json: dict[str, str] = Field(default_factory=dict)
    correct_answer: str | None = None
    solution_latex: str | None = None
    category_id: uuid.UUID | None = None
    year: int | None = None
    subject: str = "Matematika"
    topic: str | None = None
    subtopic: str | None = None
    question_number: str | None = None
    question_type: str = "mcq_5"
    difficulty: Literal["easy", "medium", "hard", "hots"] = "medium"
    tags_json: list[str] = Field(default_factory=list)
    status: Literal["approved", "pending_review"] = "approved"


class ParseTexRequest(BaseModel):
    raw_tex: str = Field(min_length=3)


class ParsedTexQuestionOut(BaseModel):
    question_number: str | None
    question_latex: str
    options: dict[str, str]
    correct_answer: str | None
    solution_latex: str | None
    question_type: str


class ImportTexRequest(BaseModel):
    raw_tex: str = Field(min_length=3)
    category_id: uuid.UUID | None = None
    year: int | None = None
    subject: str = "Matematika"
    topic: str | None = None
    subtopic: str | None = None
    difficulty: Literal["easy", "medium", "hard", "hots"] = "medium"
    status: Literal["approved", "pending_review"] = "approved"


class LibraryLatexExportRequest(BaseModel):
    question_ids: list[uuid.UUID] = Field(min_length=1)
    title: str = "Kumpulan Soal UTBK Matematika"
    include_answers: bool = False
    include_solutions: bool = False


class LibraryLatexExportResponse(BaseModel):
    filename: str
    question_count: int
    latex_source: str
