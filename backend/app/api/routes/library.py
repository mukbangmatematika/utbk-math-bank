"""Module C API routes: Verified Original UTBK Question Library."""

from datetime import datetime, timezone
import re
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import Integer, cast, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.security import require_user
from app.models.category import Category
from app.models.question import OriginalQuestion, QuestionVersion
from app.models.user import User
from app.schemas.library import (
    DirectQuestionCreate,
    ImportTexRequest,
    LibraryLatexExportRequest,
    LibraryLatexExportResponse,
    LibraryListResponse,
    ParsedTexQuestionOut,
    ParseTexRequest,
)
from app.schemas.review import ReviewDraftUpdate, ReviewQuestionOut
from app.services.activity import record_activity
from app.services.library.duplicate_detector import find_duplicate_pairs
from app.services.library.latex_exporter import render_questions_to_latex
from app.services.library.tex_importer import parse_latex_questions
from app.services.ocr.ocr_pipeline import _generate_question_code

router = APIRouter(prefix="/library", tags=["Original UTBK Library (Module C)"])


def _load_library_question(db: Session, question_id: uuid.UUID) -> OriginalQuestion:
    q = db.scalar(
        select(OriginalQuestion)
        .options(
            selectinload(OriginalQuestion.images),
            selectinload(OriginalQuestion.versions),
        )
        .where(OriginalQuestion.id == question_id)
        .execution_options(populate_existing=True)
    )
    if not q:
        raise HTTPException(status_code=404, detail="Library question not found.")
    return q


@router.get("/questions", response_model=LibraryListResponse)
def list_library_questions(
    q: str | None = None,
    year: int | None = None,
    category_id: uuid.UUID | None = None,
    subject: str | None = None,
    topic: str | None = None,
    subtopic: str | None = None,
    difficulty: str | None = None,
    question_type: str | None = None,
    include_archived: bool = False,
    sort: str = "newest",
    limit: int = 100,
    offset: int = 0,
    db: Session = Depends(get_db),
) -> LibraryListResponse:
    """Search, filter, and sort verified (approved) original UTBK questions."""
    base_filter = [OriginalQuestion.deleted_at.is_(None), OriginalQuestion.status == "approved"]
    if include_archived:
        base_filter = [OriginalQuestion.deleted_at.is_(None), OriginalQuestion.is_archived.is_(True)]
    else:
        base_filter.append(OriginalQuestion.is_archived.is_(False))

    stmt = (
        select(OriginalQuestion)
        .options(
            selectinload(OriginalQuestion.images),
            selectinload(OriginalQuestion.versions),
        )
        .where(*base_filter)
    )

    if q and q.strip():
        kw = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                OriginalQuestion.question_code.ilike(kw),
                OriginalQuestion.question_latex.ilike(kw),
                OriginalQuestion.topic.ilike(kw),
                OriginalQuestion.subtopic.ilike(kw),
                OriginalQuestion.subject.ilike(kw),
            )
        )
    if year is not None:
        stmt = stmt.where(OriginalQuestion.year == year)
    if category_id is not None:
        stmt = stmt.where(OriginalQuestion.category_id == category_id)
    if subject and subject.strip():
        stmt = stmt.where(OriginalQuestion.subject.ilike(f"%{subject.strip()}%"))
    if topic and topic.strip():
        stmt = stmt.where(OriginalQuestion.topic.ilike(f"%{topic.strip()}%"))
    if subtopic and subtopic.strip():
        stmt = stmt.where(OriginalQuestion.subtopic.ilike(f"%{subtopic.strip()}%"))
    if difficulty and difficulty.strip():
        stmt = stmt.where(OriginalQuestion.difficulty == difficulty.strip())
    if question_type and question_type.strip():
        stmt = stmt.where(OriginalQuestion.question_type == question_type.strip())

    # Sort options
    if sort == "oldest":
        stmt = stmt.order_by(OriginalQuestion.created_at.asc())
    elif sort == "updated":
        stmt = stmt.order_by(OriginalQuestion.updated_at.desc())
    elif sort == "question_number_asc":
        stmt = stmt.order_by(
            cast(func.coalesce(OriginalQuestion.question_number, "9999"), Integer).asc(),
            OriginalQuestion.created_at.asc(),
        )
    elif sort == "question_number_desc":
        stmt = stmt.order_by(
            cast(func.coalesce(OriginalQuestion.question_number, "0"), Integer).desc(),
            OriginalQuestion.created_at.desc(),
        )
    else:
        stmt = stmt.order_by(OriginalQuestion.created_at.desc())

    all_matching = list(db.scalars(stmt).all())
    total = len(all_matching)
    paged = all_matching[offset : offset + min(limit, 200)]

    years_rows = db.scalars(
        select(OriginalQuestion.year)
        .where(
            OriginalQuestion.deleted_at.is_(None),
            OriginalQuestion.status == "approved",
            OriginalQuestion.is_archived.is_(False),
            OriginalQuestion.year.is_not(None),
        )
        .distinct()
        .order_by(OriginalQuestion.year.desc())
    ).all()
    topics_rows = db.scalars(
        select(OriginalQuestion.topic)
        .where(
            OriginalQuestion.deleted_at.is_(None),
            OriginalQuestion.status == "approved",
            OriginalQuestion.is_archived.is_(False),
            OriginalQuestion.topic.is_not(None),
        )
        .distinct()
        .order_by(OriginalQuestion.topic.asc())
    ).all()
    subtopics_rows = db.scalars(
        select(OriginalQuestion.subtopic)
        .where(
            OriginalQuestion.deleted_at.is_(None),
            OriginalQuestion.status == "approved",
            OriginalQuestion.is_archived.is_(False),
            OriginalQuestion.subtopic.is_not(None),
        )
        .distinct()
        .order_by(OriginalQuestion.subtopic.asc())
    ).all()

    split_topics: list[str] = []
    seen_topics: set[str] = set()
    for raw_t in topics_rows:
        for part in (raw_t or "").split(","):
            cleaned = " ".join(part.strip().split())
            if cleaned and cleaned.lower() not in seen_topics:
                seen_topics.add(cleaned.lower())
                split_topics.append(cleaned)
    split_topics.sort(key=lambda s: s.lower())

    return LibraryListResponse(
        total=total,
        available_years=[y for y in years_rows if y is not None],
        available_topics=split_topics,
        available_subtopics=[st for st in subtopics_rows if st],
        items=paged,
    )


@router.post("/questions/direct", response_model=ReviewQuestionOut, status_code=201)
def create_direct_latex_question(
    payload: DirectQuestionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_user),
) -> OriginalQuestion:
    """Save an already-typed LaTeX question directly into Original Library (bypasses OCR)."""
    cat_slug = None
    if payload.category_id is not None:
        cat = db.get(Category, payload.category_id)
        if cat:
            cat_slug = cat.slug

    cleaned_options = {k: v.strip() for k, v in (payload.options_json or {}).items() if v and v.strip()}
    question = OriginalQuestion(
        question_code=_generate_question_code(payload.year, cat_slug),
        category_id=payload.category_id,
        year=payload.year,
        subject=payload.subject or "Matematika",
        topic=payload.topic.strip() if payload.topic else None,
        subtopic=payload.subtopic.strip() if payload.subtopic else None,
        question_number=payload.question_number.strip() if payload.question_number else None,
        question_type=payload.question_type,
        question_latex=payload.question_latex.strip(),
        options_json=cleaned_options,
        correct_answer=payload.correct_answer.strip() if payload.correct_answer else None,
        solution_latex=payload.solution_latex.strip() if payload.solution_latex else None,
        difficulty=payload.difficulty,
        status=payload.status,
        tags_json=payload.tags_json or [],
        ocr_model_used="direct-latex-entry",
    )
    db.add(question)
    db.flush()
    db.add(
        QuestionVersion(
            question_id=question.id,
            version_number=1,
            snapshot_json={
                "question_latex": question.question_latex,
                "options_json": question.options_json,
                "correct_answer": question.correct_answer,
                "solution_latex": question.solution_latex,
                "topic": question.topic,
                "difficulty": question.difficulty,
                "status": question.status,
            },
            change_note="Direct LaTeX entry (no OCR)",
        )
    )
    db.commit()
    record_activity(
        db,
        current_user,
        action="create_question",
        entity_type="question",
        entity_id=question.id,
        summary=f"Menambah soal langsung ke Library: {question.question_code}",
    )
    return _load_library_question(db, question.id)


@router.post("/questions/parse-tex", response_model=list[ParsedTexQuestionOut])
def preview_parse_tex(payload: ParseTexRequest) -> list[ParsedTexQuestionOut]:
    """Parse pasted or uploaded .tex source into structured questions for preview before import."""
    parsed = parse_latex_questions(payload.raw_tex)
    return [
        ParsedTexQuestionOut(
            question_number=p.question_number,
            question_latex=p.question_latex,
            options=p.options,
            correct_answer=p.correct_answer,
            solution_latex=p.solution_latex,
            question_type=p.question_type,
        )
        for p in parsed
    ]


@router.post("/questions/import-tex", response_model=list[ReviewQuestionOut], status_code=201)
def import_tex_questions(
    payload: ImportTexRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_user),
) -> list[OriginalQuestion]:
    """Import multiple pre-typed LaTeX questions directly into Original Library (default approved)."""
    parsed = parse_latex_questions(payload.raw_tex)
    if not parsed:
        raise HTTPException(
            status_code=400,
            detail="Tidak ditemukan soal valid dalam teks LaTeX. Pastikan menggunakan \\item atau penomoran 1., 2., dst.",
        )

    cat_slug = None
    if payload.category_id is not None:
        cat = db.get(Category, payload.category_id)
        if cat:
            cat_slug = cat.slug

    created_ids: list[uuid.UUID] = []
    for item in parsed:
        question = OriginalQuestion(
            question_code=_generate_question_code(payload.year, cat_slug),
            category_id=payload.category_id,
            year=payload.year,
            subject=payload.subject or "Matematika",
            topic=payload.topic.strip() if payload.topic else None,
            subtopic=payload.subtopic.strip() if payload.subtopic else None,
            question_number=item.question_number,
            question_type=item.question_type,
            question_latex=item.question_latex,
            options_json=item.options,
            correct_answer=item.correct_answer,
            solution_latex=item.solution_latex,
            difficulty=payload.difficulty,
            status=payload.status,
            ocr_model_used="direct-tex-import",
        )
        db.add(question)
        db.flush()
        db.add(
            QuestionVersion(
                question_id=question.id,
                version_number=1,
                snapshot_json={
                    "question_latex": question.question_latex,
                    "options_json": question.options_json,
                    "correct_answer": question.correct_answer,
                    "solution_latex": question.solution_latex,
                    "topic": question.topic,
                    "difficulty": question.difficulty,
                    "status": question.status,
                },
                change_note="Direct .tex import (no OCR)",
            )
        )
        created_ids.append(question.id)

    db.commit()
    record_activity(
        db,
        current_user,
        action="import_tex",
        entity_type="question",
        summary=f"Mengimpor {len(created_ids)} soal dari .tex ke Library",
    )
    return [_load_library_question(db, qid) for qid in created_ids]


@router.patch("/questions/{question_id}", response_model=ReviewQuestionOut)
def update_library_question(
    question_id: uuid.UUID,
    payload: ReviewDraftUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_user),
) -> OriginalQuestion:
    """Edit metadata or LaTeX for an existing library question with version history."""
    question = _load_library_question(db, question_id)
    if payload.expected_updated_at is not None and question.updated_at is not None:
        current_ts = question.updated_at.replace(tzinfo=None)
        expected_ts = payload.expected_updated_at.replace(tzinfo=None)
        if abs((current_ts - expected_ts).total_seconds()) > 1.0:
            raise HTTPException(
                status_code=409,
                detail="Konflik pembaruan: soal ini sudah diubah sebelumnya. Muat ulang sebelum menyimpan.",
            )
    data = payload.model_dump(
        exclude_unset=True, exclude={"change_note", "expected_updated_at"}
    )
    for field, value in data.items():
        setattr(question, field, value)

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
            change_note=payload.change_note or "Edited in Original Library",
        )
    )
    db.commit()
    record_activity(
        db,
        current_user,
        action="edit_question",
        entity_type="question",
        entity_id=question.id,
        summary=f"Mengedit soal {question.question_code}",
    )
    return _load_library_question(db, question_id)


@router.post("/questions/{question_id}/archive", response_model=ReviewQuestionOut)
def archive_library_question(
    question_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_user),
) -> OriginalQuestion:
    """Safely archive a question out of the active library."""
    question = _load_library_question(db, question_id)
    question.is_archived = True
    db.commit()
    record_activity(
        db,
        current_user,
        action="archive_question",
        entity_type="question",
        entity_id=question.id,
        summary=f"Mengarsipkan soal {question.question_code}",
    )
    return _load_library_question(db, question_id)


@router.post("/questions/{question_id}/restore", response_model=ReviewQuestionOut)
def restore_library_question(
    question_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_user),
) -> OriginalQuestion:
    """Restore an archived question back to the active library."""
    question = _load_library_question(db, question_id)
    question.is_archived = False
    db.commit()
    record_activity(
        db,
        current_user,
        action="restore_question",
        entity_type="question",
        entity_id=question.id,
        summary=f"Memulihkan soal {question.question_code} dari arsip",
    )
    return _load_library_question(db, question_id)


@router.delete("/questions/{question_id}", status_code=204)
def delete_library_question(
    question_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_user),
) -> None:
    """Move an OriginalQuestion to Recycle Bin (soft delete)."""
    question = db.get(OriginalQuestion, question_id)
    if not question or question.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Question not found.")
    question.deleted_at = datetime.now(timezone.utc)
    db.commit()
    record_activity(
        db,
        current_user,
        action="trash_question",
        entity_type="question",
        entity_id=question_id,
        summary=f"Memindahkan soal {question.question_code} ke Recycle Bin",
    )


@router.get("/duplicates")
def detect_duplicates(
    threshold: float = 0.72,
    question_id: uuid.UUID | None = None,
    db: Session = Depends(get_db),
) -> dict:
    """Detect duplicate or near-duplicate approved questions in the library."""
    questions = list(
        db.scalars(
            select(OriginalQuestion).where(
                OriginalQuestion.deleted_at.is_(None),
                OriginalQuestion.status == "approved",
                OriginalQuestion.is_archived.is_(False),
            )
        ).all()
    )
    matches = find_duplicate_pairs(
        questions=questions,
        threshold=max(0.3, min(1.0, threshold)),
        target_question_id=question_id,
    )
    return {"total_checked": len(questions), "matches_count": len(matches), "matches": matches}


@router.post("/export-latex", response_model=LibraryLatexExportResponse)
def export_selected_to_latex(
    payload: LibraryLatexExportRequest, db: Session = Depends(get_db)
) -> LibraryLatexExportResponse:
    """Export selected library questions into a standalone Indonesian LaTeX document."""
    rows = list(
        db.scalars(
            select(OriginalQuestion).where(OriginalQuestion.id.in_(payload.question_ids))
        ).all()
    )
    by_id = {q.id: q for q in rows}
    ordered = [by_id[qid] for qid in payload.question_ids if qid in by_id]
    if not ordered:
        raise HTTPException(status_code=404, detail="No matching questions found for export.")

    latex_source = render_questions_to_latex(
        questions=ordered,
        title=payload.title,
        include_answers=payload.include_answers,
        include_solutions=payload.include_solutions,
    )
    slug = re.sub(r"[^a-z0-9]+", "_", payload.title.lower()).strip("_") or "utbk_export"
    return LibraryLatexExportResponse(
        filename=f"{slug}.tex",
        question_count=len(ordered),
        latex_source=latex_source,
    )
