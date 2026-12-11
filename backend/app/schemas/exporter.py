"""Pydantic schemas for Section 2 LaTeX Document Builder & Exported Documents."""

from datetime import datetime
from typing import Literal
import uuid

from pydantic import BaseModel, ConfigDict, Field


class ExportSelectionItem(BaseModel):
    question_source: Literal["original", "modified"]
    question_id: uuid.UUID
    custom_number: str | None = None


class BuildDocumentRequest(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    subtitle: str = "Modul Latihan & Pembahasan Matematika UTBK/SNBT"
    author: str = "Tutor Matematika"
    institution: str = "Program Persiapan UTBK/SNBT"
    module_type: Literal["original_module", "modified_simulation", "mixed_custom"] = "original_module"
    output_mode: Literal["questions_only", "answer_key", "full_solutions"] = "questions_only"
    include_cover: bool = True
    header_left: str = "UTBK/SNBT Matematika"
    header_right: str = ""
    footer_left: str = "Dokumen Privat Tutor"
    footer_right: str = r"Halaman \thepage"
    start_number: int = Field(default=1, ge=1)
    include_tikz: bool = True
    instructions: str = (
        "Kerjakan setiap soal dengan teliti. Pilihlah satu jawaban yang paling tepat "
        "dari pilihan (A), (B), (C), (D), atau (E)."
    )
    items: list[ExportSelectionItem] = Field(min_length=1)
    compile_pdf: bool = True
    preferred_compiler: Literal["pdflatex", "xelatex"] = "pdflatex"


class PreviewTexResponse(BaseModel):
    latex_source: str
    item_count: int


class ExportDocumentItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    question_source: str
    question_id: uuid.UUID
    sort_order: int
    custom_number: str | None


class ExportDocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    module_type: str
    output_mode: str
    config_json: dict | None
    tex_local_path: str | None
    pdf_local_path: str | None
    tex_gdrive_file_id: str | None
    pdf_gdrive_file_id: str | None
    compile_status: str
    created_at: datetime
    items: list[ExportDocumentItemOut] = []
    has_tex: bool = False
    has_pdf: bool = False
    compile_log: str | None = None
