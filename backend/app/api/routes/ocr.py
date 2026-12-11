"""OCR cost estimation, job execution, and extracted question preview routes."""

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.models.ocr import OCRJob
from app.models.question import OriginalQuestion
from app.schemas.ocr import OCREstimateRequest, OCREstimateResponse, OCRJobOut, OCRRunRequest
from app.services.ai.base import (
    ExtractedDiagramRegion,
    ExtractedQuestionItem,
    VisionAIProvider,
)
from app.services.ai.registry import get_vision_provider
from app.services.ocr.ocr_pipeline import OCRPipelineService
from app.services.storage.cloud_cache import ensure_source_file_local
from pydantic import BaseModel, Field

router = APIRouter(prefix="/ocr", tags=["Mathematical OCR"])


class OCRImportDiagramIn(BaseModel):
    figure_label: str = "fig_1"
    image_index: int = 0
    box_2d: list[int] = Field(default_factory=list)
    caption: str | None = None


class OCRImportQuestionIn(BaseModel):
    question_number: str | None = None
    question_latex: str
    options: dict[str, str] = Field(default_factory=dict)
    question_type: str = "mcq_5"
    suggested_category_slug: str | None = None
    suggested_topic: str | None = None
    suggested_subtopic: str | None = None
    suggested_difficulty: str = "medium"
    confidence: float = 0.95
    diagrams: list[OCRImportDiagramIn] = Field(default_factory=list)


class OCRImportRequest(BaseModel):
    file_ids: list[uuid.UUID] = Field(min_length=1)
    questions: list[OCRImportQuestionIn] = Field(min_length=1)
    model_used: str = "antigravity-agent"


def get_ocr_pipeline(
    provider: VisionAIProvider = Depends(get_vision_provider),
) -> OCRPipelineService:
    """Dependency allowing clean provider overrides in tests."""
    return OCRPipelineService(provider=provider)


@router.post("/estimate", response_model=OCREstimateResponse)
def estimate_ocr(
    payload: OCREstimateRequest,
    db: Session = Depends(get_db),
    pipeline: OCRPipelineService = Depends(get_ocr_pipeline),
) -> dict:
    """Estimate tokens, cache hits, and USD cost before calling the Vision API."""
    return pipeline.estimate_job(
        db=db,
        file_ids=payload.file_ids,
        mode=payload.mode,
        model_tier=payload.model_tier,
        explicit_model=payload.explicit_model,
    )


@router.post("/run", response_model=OCRJobOut, status_code=201)
def run_ocr(
    payload: OCRRunRequest,
    db: Session = Depends(get_db),
    pipeline: OCRPipelineService = Depends(get_ocr_pipeline),
) -> OCRJob:
    """Run mathematical OCR on selected pages or a multi-image question group."""
    return pipeline.run_ocr_job(
        db=db,
        file_ids=payload.file_ids,
        mode=payload.mode,
        model_tier=payload.model_tier,
        explicit_model=payload.explicit_model,
        bypass_cache=payload.bypass_cache,
    )


@router.post("/import", status_code=201)
def import_ocr_results_from_agent(
    payload: OCRImportRequest,
    db: Session = Depends(get_db),
    pipeline: OCRPipelineService = Depends(get_ocr_pipeline),
) -> dict:
    """Agent-Assisted OCR Import (zero API key): link source scans, crop diagrams, save as pending_review."""
    files = pipeline._load_target_files(db, payload.file_ids)
    image_paths = [
        ensure_source_file_local(db, sf, pipeline.local_store, thumbnail=False)
        or pipeline.local_store.resolve_safe_path(sf.local_path)
        for sf in files
    ]

    items = [
        ExtractedQuestionItem(
            question_number=q.question_number,
            question_latex=q.question_latex,
            options=q.options,
            question_type=q.question_type,
            suggested_category_slug=q.suggested_category_slug,
            suggested_topic=q.suggested_topic,
            suggested_subtopic=q.suggested_subtopic,
            suggested_difficulty=q.suggested_difficulty,
            confidence=q.confidence,
            diagrams=[
                ExtractedDiagramRegion(
                    figure_label=d.figure_label,
                    image_index=d.image_index,
                    box_2d=d.box_2d,
                    caption=d.caption,
                )
                for d in q.diagrams
            ],
        )
        for q in payload.questions
    ]

    created = pipeline._persist_extracted_questions(
        db=db,
        group_files=files,
        image_paths=image_paths,
        extracted_items=items,
        raw_payload={"source": "agent_import", "model_used": payload.model_used},
        model_name=payload.model_used,
    )
    for sf in files:
        sf.extraction_status = "ocr_done"
    db.commit()
    return {
        "imported_count": len(created),
        "question_ids": [str(q.id) for q in created],
    }


@router.get("/jobs", response_model=list[OCRJobOut])
def list_ocr_jobs(limit: int = 30, db: Session = Depends(get_db)) -> list[OCRJob]:
    """List recent OCR jobs and their progress/status."""
    stmt = select(OCRJob).order_by(OCRJob.created_at.desc()).limit(min(limit, 100))
    return list(db.scalars(stmt).all())


@router.get("/jobs/{job_id}", response_model=OCRJobOut)
def get_ocr_job(job_id: uuid.UUID, db: Session = Depends(get_db)) -> OCRJob:
    """Get status of a specific OCR job."""
    job = db.get(OCRJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="OCR job not found.")
    return job


@router.get("/extracted-preview")
def list_extracted_preview(limit: int = 20, db: Session = Depends(get_db)) -> list[dict]:
    """Preview recently extracted questions awaiting review (Phase 2 verification helper)."""
    stmt = (
        select(OriginalQuestion)
        .options(selectinload(OriginalQuestion.images))
        .where(
            OriginalQuestion.deleted_at.is_(None),
            OriginalQuestion.is_archived.is_(False),
        )
        .order_by(OriginalQuestion.created_at.desc())
        .limit(min(limit, 100))
    )
    questions = db.scalars(stmt).all()
    return [
        {
            "id": str(q.id),
            "question_code": q.question_code,
            "question_number": q.question_number,
            "question_latex": q.question_latex,
            "options_json": q.options_json or {},
            "topic": q.topic,
            "difficulty": q.difficulty,
            "status": q.status,
            "has_diagram": q.has_diagram,
            "ocr_model_used": q.ocr_model_used,
            "ocr_confidence": q.ocr_confidence,
            "diagram_count": sum(1 for img in q.images if img.image_role == "extracted_diagram"),
            "created_at": q.created_at.isoformat(),
        }
        for q in questions
    ]
