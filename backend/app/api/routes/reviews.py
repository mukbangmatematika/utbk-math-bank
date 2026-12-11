"""Module B API routes: side-by-side LaTeX review queue, draft saves, approve/reject, bulk review, and reprocess."""

from pathlib import Path
import uuid

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.security import require_user
from app.models.question import OriginalQuestion, QuestionImage, QuestionVersion
from app.models.user import User
from app.schemas.review import (
    BulkReviewDecisionRequest,
    ReprocessQuestionRequest,
    ReviewDecisionRequest,
    ReviewDraftUpdate,
    ReviewQuestionOut,
    ReviewQueueResponse,
)
from app.api.routes.ocr import get_ocr_pipeline
from app.services.activity import record_activity
from app.services.ocr.ocr_pipeline import OCRPipelineService
from app.services.storage.cloud_cache import ensure_question_image_local
from app.services.storage.local_store import LocalStorageService

router = APIRouter(prefix="/reviews", tags=["Review Editor (Module B)"])


def _load_question_or_404(db: Session, question_id: uuid.UUID) -> OriginalQuestion:
    stmt = (
        select(OriginalQuestion)
        .options(
            selectinload(OriginalQuestion.images),
            selectinload(OriginalQuestion.versions),
        )
        .where(OriginalQuestion.id == question_id)
        .execution_options(populate_existing=True)
    )
    q = db.scalar(stmt)
    if not q:
        raise HTTPException(status_code=404, detail="Question not found.")
    return q


def _apply_updates(question: OriginalQuestion, updates: ReviewDraftUpdate) -> None:
    if updates.expected_updated_at is not None and question.updated_at is not None:
        current_ts = question.updated_at.replace(tzinfo=None)
        expected_ts = updates.expected_updated_at.replace(tzinfo=None)
        if abs((current_ts - expected_ts).total_seconds()) > 1.0:
            raise HTTPException(
                status_code=409,
                detail="Konflik pembaruan: soal ini sudah diubah di tempat lain. Muat ulang sebelum menyimpan.",
            )
    data = updates.model_dump(
        exclude_unset=True, exclude={"change_note", "expected_updated_at"}
    )
    for field, value in data.items():
        setattr(question, field, value)


def _record_version(db: Session, question: OriginalQuestion, change_note: str) -> None:
    next_ver = max((v.version_number for v in question.versions), default=0) + 1
    db.add(
        QuestionVersion(
            question_id=question.id,
            version_number=next_ver,
            snapshot_json={
                "question_latex": question.question_latex,
                "options_json": question.options_json,
                "correct_answer": question.correct_answer,
                "solution_latex": question.solution_latex,
                "topic": question.topic,
                "difficulty": question.difficulty,
                "status": question.status,
            },
            change_note=change_note[:255],
        )
    )


@router.get("/queue", response_model=ReviewQueueResponse)
def get_review_queue(
    status: str = "pending_review",
    document_id: uuid.UUID | None = None,
    category_id: uuid.UUID | None = None,
    db: Session = Depends(get_db),
) -> ReviewQueueResponse:
    """List questions for review along with counts per status."""
    count_rows = db.execute(
        select(OriginalQuestion.status, func.count(OriginalQuestion.id))
        .where(
            OriginalQuestion.deleted_at.is_(None),
            OriginalQuestion.is_archived.is_(False),
        )
        .group_by(OriginalQuestion.status)
    ).all()
    counts = {"pending_review": 0, "needs_correction": 0, "approved": 0, "all": 0}
    for st, cnt in count_rows:
        if st in counts:
            counts[st] = cnt
        counts["all"] += cnt

    stmt = (
        select(OriginalQuestion)
        .options(
            selectinload(OriginalQuestion.images),
            selectinload(OriginalQuestion.versions),
        )
        .where(
            OriginalQuestion.deleted_at.is_(None),
            OriginalQuestion.is_archived.is_(False),
        )
        .order_by(OriginalQuestion.created_at.asc(), OriginalQuestion.question_number.asc())
    )
    if status != "all":
        stmt = stmt.where(OriginalQuestion.status == status)
    if document_id is not None:
        stmt = stmt.where(OriginalQuestion.source_document_id == document_id)
    if category_id is not None:
        stmt = stmt.where(OriginalQuestion.category_id == category_id)

    items = list(db.scalars(stmt).all())
    return ReviewQueueResponse(counts=counts, items=items)


@router.get("/questions/{question_id}", response_model=ReviewQuestionOut)
def get_review_question(question_id: uuid.UUID, db: Session = Depends(get_db)) -> OriginalQuestion:
    """Return full detail, linked images, and version history for one question."""
    return _load_question_or_404(db, question_id)


@router.get("/images/{image_id}")
def serve_question_image(image_id: uuid.UUID, db: Session = Depends(get_db)) -> FileResponse:
    """Serve a question's original scan image or cropped diagram figure (with Drive fallback)."""
    img = db.get(QuestionImage, image_id)
    if not img:
        raise HTTPException(status_code=404, detail="Question image not found.")
    local_store = LocalStorageService()
    resolved = ensure_question_image_local(db, img, local_store)
    if not resolved or not resolved.exists():
        raise HTTPException(status_code=404, detail="Image file missing on disk.")
    return FileResponse(path=Path(resolved))


@router.get("/figures/{question_id}/{filename}")
def serve_figure_by_name(
    question_id: uuid.UUID, filename: str, db: Session = Depends(get_db)
) -> FileResponse:
    """Serve cropped figure referenced inside \\includegraphics{figures/<id>/<filename>}."""
    local_store = LocalStorageService()
    safe_name = Path(filename).name
    target = local_store.resolve_safe_path(
        str(local_store.base_dir / "figures" / str(question_id) / safe_name)
    )
    if not target.exists():
        imgs = list(
            db.scalars(
                select(QuestionImage).where(
                    QuestionImage.question_id == question_id,
                    QuestionImage.image_role == "extracted_diagram",
                )
            ).all()
        )
        matched = next(
            (im for im in imgs if Path(im.local_path.replace("\\", "/")).name == safe_name),
            None,
        )
        if matched:
            recovered = ensure_question_image_local(db, matched, local_store)
            if recovered and recovered.exists():
                target = recovered
    if not target.exists():
        raise HTTPException(status_code=404, detail="Figure image not found.")
    return FileResponse(path=target, media_type="image/png")


@router.patch("/questions/{question_id}", response_model=ReviewQuestionOut)
def save_review_draft(
    question_id: uuid.UUID,
    payload: ReviewDraftUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_user),
) -> OriginalQuestion:
    """Save edits as draft without changing approval status (creates a new QuestionVersion)."""
    question = _load_question_or_404(db, question_id)
    _apply_updates(question, payload)
    _record_version(db, question, payload.change_note or "Saved draft edits in Review Editor")
    db.commit()
    record_activity(
        db,
        current_user,
        action="edit_review_draft",
        entity_type="question",
        entity_id=question.id,
        summary=f"Menyimpan draft review soal {question.question_code}",
    )
    return _load_question_or_404(db, question_id)


@router.post("/questions/{question_id}/decision", response_model=ReviewQuestionOut)
def submit_review_decision(
    question_id: uuid.UUID,
    payload: ReviewDecisionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_user),
) -> OriginalQuestion:
    """Apply Approve, Reject (Needs Correction), or Save as Draft with optional inline edits."""
    question = _load_question_or_404(db, question_id)
    if payload.updates:
        _apply_updates(question, payload.updates)

    if payload.action == "approve":
        question.status = "approved"
        note = payload.reason or "Approved into verified library"
    elif payload.action == "reject":
        question.status = "needs_correction"
        note = payload.reason or "Rejected / marked Needs Correction"
    else:
        # draft keeps pending_review unless currently needs_correction
        if question.status == "approved":
            question.status = "pending_review"
        note = (
            (payload.updates.change_note if payload.updates else None)
            or payload.reason
            or "Saved as draft"
        )

    _record_version(db, question, note)
    db.commit()
    record_activity(
        db,
        current_user,
        action=f"review_{payload.action}",
        entity_type="question",
        entity_id=question.id,
        summary=f"Review soal {question.question_code}: {payload.action}",
    )
    return _load_question_or_404(db, question_id)


@router.post("/questions/{question_id}/reprocess", response_model=ReviewQuestionOut)
def reprocess_question_ocr(
    question_id: uuid.UUID,
    payload: ReprocessQuestionRequest,
    db: Session = Depends(get_db),
    pipeline: OCRPipelineService = Depends(get_ocr_pipeline),
) -> OriginalQuestion:
    """Re-run Vision OCR on the question's source scan images with a chosen model tier."""
    question = _load_question_or_404(db, question_id)
    updated = pipeline.reprocess_question(
        db=db,
        question=question,
        model_tier=payload.model_tier,
        explicit_model=payload.explicit_model,
    )
    return _load_question_or_404(db, updated.id)


@router.post("/bulk-decision")
def bulk_review_decision(
    payload: BulkReviewDecisionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_user),
) -> dict[str, int]:
    """Apply a bulk review status transition across multiple selected questions."""
    questions = list(
        db.scalars(
            select(OriginalQuestion)
            .options(selectinload(OriginalQuestion.versions))
            .where(OriginalQuestion.id.in_(payload.question_ids))
        ).all()
    )
    if not questions:
        raise HTTPException(status_code=404, detail="No matching questions found.")

    updated_count = 0
    for q in questions:
        if payload.action == "archive":
            q.is_archived = True
            q.status = "archived"
            note = payload.reason or "Bulk archived"
        elif payload.action == "approve":
            q.status = "approved"
            note = payload.reason or "Bulk approved"
        elif payload.action == "reject":
            q.status = "needs_correction"
            note = payload.reason or "Bulk marked Needs Correction"
        else:
            q.status = "pending_review"
            note = payload.reason or "Bulk moved to Pending Review"

        _record_version(db, q, note)
        updated_count += 1

    db.commit()
    record_activity(
        db,
        current_user,
        action=f"bulk_review_{payload.action}",
        entity_type="question",
        summary=f"Bulk review ({payload.action}) pada {updated_count} soal",
    )
    return {"updated_count": updated_count}


@router.post("/questions/{question_id}/restore-version/{version_number}", response_model=ReviewQuestionOut)
def restore_question_version(
    question_id: uuid.UUID, version_number: int, db: Session = Depends(get_db)
) -> OriginalQuestion:
    """Restore an earlier QuestionVersion snapshot and record a new audit version."""
    question = _load_question_or_404(db, question_id)
    target = next((v for v in question.versions if v.version_number == version_number), None)
    if not target:
        raise HTTPException(status_code=404, detail=f"Version v{version_number} not found.")

    snap = target.snapshot_json or {}
    for field in (
        "question_latex",
        "options_json",
        "correct_answer",
        "solution_latex",
        "topic",
        "difficulty",
        "status",
    ):
        if field in snap:
            setattr(question, field, snap[field])

    _record_version(db, question, f"Restored from v{version_number}")
    db.commit()
    return _load_question_or_404(db, question_id)
