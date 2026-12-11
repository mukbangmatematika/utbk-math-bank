"""Module D API routes: RAG retrieval, AI generation, Agent JSON import, SymPy re-verification, and Modified Library."""

from datetime import datetime, timezone
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.models.question import ModifiedQuestion, OriginalQuestion
from app.schemas.generator import (
    BulkModifiedDecisionRequest,
    GeneratorQueryRequest,
    ImportModifiedQuestionsRequest,
    ModifiedDecisionRequest,
    ModifiedQuestionOut,
    ModifiedQuestionUpdate,
    ModifiedReferenceLinkOut,
    RetrievalBundleResponse,
)
from app.services.generator.generator_service import (
    GeneratedQuestionDraft,
    ModifiedGeneratorService,
)
from app.services.generator.sympy_verifier import verify_question_math

router = APIRouter(tags=["AI Question Generator & Modified Library (Module D)"])


def get_generator_service() -> ModifiedGeneratorService:
    """Dependency allowing clean provider overrides in tests."""
    return ModifiedGeneratorService()


def _serialize_modified(db: Session, items: list[ModifiedQuestion]) -> list[ModifiedQuestionOut]:
    orig_ids = {
        ref.original_question_id
        for item in items
        for ref in item.references
    }
    orig_by_id: dict[uuid.UUID, OriginalQuestion] = {}
    if orig_ids:
        orig_rows = db.scalars(
            select(OriginalQuestion).where(OriginalQuestion.id.in_(orig_ids))
        ).all()
        orig_by_id = {q.id: q for q in orig_rows}

    result: list[ModifiedQuestionOut] = []
    for item in items:
        links = []
        for ref in item.references:
            orig = orig_by_id.get(ref.original_question_id)
            links.append(
                ModifiedReferenceLinkOut(
                    original_question_id=ref.original_question_id,
                    original_question_code=orig.question_code if orig else None,
                    original_year=orig.year if orig else None,
                    original_topic=orig.topic if orig else None,
                    similarity_score=ref.similarity_score,
                )
            )
        out = ModifiedQuestionOut.model_validate(item)
        out.reference_links = links
        result.append(out)
    return result


def _load_modified_or_404(db: Session, question_id: uuid.UUID) -> ModifiedQuestion:
    q = db.scalar(
        select(ModifiedQuestion)
        .options(selectinload(ModifiedQuestion.references))
        .where(ModifiedQuestion.id == question_id)
        .execution_options(populate_existing=True)
    )
    if not q:
        raise HTTPException(status_code=404, detail="Modified question not found.")
    return q


@router.post("/generator/retrieve", response_model=RetrievalBundleResponse)
def retrieve_references_and_prompt(
    payload: GeneratorQueryRequest,
    db: Session = Depends(get_db),
    service: ModifiedGeneratorService = Depends(get_generator_service),
) -> dict:
    """Step 1 & 2: Retrieve relevant approved examples and build a ready prompt (no API key needed)."""
    return service.build_retrieval_bundle(
        db=db,
        category_id=payload.category_id,
        topic=payload.topic,
        subtopic=payload.subtopic,
        count=payload.count,
        difficulty=payload.difficulty,
        question_type=payload.question_type,
        include_solutions=payload.include_solutions,
        include_answer_keys=payload.include_answer_keys,
        reference_year=payload.reference_year,
        reference_document_id=payload.reference_document_id,
        extra_instructions=payload.extra_instructions,
    )


@router.post("/generator/generate", response_model=list[ModifiedQuestionOut], status_code=201)
def generate_modified_questions_via_api(
    payload: GeneratorQueryRequest,
    db: Session = Depends(get_db),
    service: ModifiedGeneratorService = Depends(get_generator_service),
) -> list[ModifiedQuestionOut]:
    """Automated RAG -> Gemini API -> SymPy verification -> pending_review ModifiedQuestions."""
    created = service.generate_via_api(
        db=db,
        category_id=payload.category_id,
        topic=payload.topic,
        subtopic=payload.subtopic,
        count=payload.count,
        difficulty=payload.difficulty,
        question_type=payload.question_type,
        include_solutions=payload.include_solutions,
        include_answer_keys=payload.include_answer_keys,
        reference_year=payload.reference_year,
        reference_document_id=payload.reference_document_id,
        extra_instructions=payload.extra_instructions,
        explicit_model=payload.explicit_model,
    )
    loaded = [
        _load_modified_or_404(db, m.id) for m in created
    ]
    return _serialize_modified(db, loaded)


@router.post("/generator/import", response_model=list[ModifiedQuestionOut], status_code=201)
def import_modified_questions_from_agent(
    payload: ImportModifiedQuestionsRequest,
    db: Session = Depends(get_db),
    service: ModifiedGeneratorService = Depends(get_generator_service),
) -> list[ModifiedQuestionOut]:
    """Agent-Assisted Mode (zero API key): import JSON questions, run SymPy check, and save with provenance."""
    refs: list[tuple[OriginalQuestion, float]] = []
    if payload.reference_question_ids:
        origs = db.scalars(
            select(OriginalQuestion).where(OriginalQuestion.id.in_(payload.reference_question_ids))
        ).all()
        refs = [(q, 1.0) for q in origs]

    drafts = [
        GeneratedQuestionDraft(
            question_latex=item.question_latex,
            options=item.options,
            correct_answer=item.correct_answer,
            solution_latex=item.solution_latex,
            verification_expression=item.verification_expression,
            topic=item.topic,
            subtopic=item.subtopic,
            difficulty=item.difficulty,
            question_type=item.question_type,
            concept_analysis=item.concept_analysis,
        )
        for item in payload.questions
    ]

    created = service.persist_verified_drafts(
        db=db,
        drafts=drafts,
        reference_questions=refs,
        category_id=payload.category_id,
        default_topic=payload.topic,
        default_subtopic=payload.subtopic,
        default_difficulty=payload.difficulty,
        default_question_type=payload.question_type,
        generation_params={"source_mode": "agent_json_import", "count": len(drafts)},
        model_used=payload.model_used,
    )
    loaded = [_load_modified_or_404(db, m.id) for m in created]
    return _serialize_modified(db, loaded)


@router.get("/modified-questions", response_model=list[ModifiedQuestionOut])
def list_modified_questions(
    status: str = "all",
    q: str | None = None,
    category_id: uuid.UUID | None = None,
    topic: str | None = None,
    difficulty: str | None = None,
    verification_status: str | None = None,
    db: Session = Depends(get_db),
) -> list[ModifiedQuestionOut]:
    """List questions in the separate MODIFIED UTBK QUESTIONS collection."""
    stmt = (
        select(ModifiedQuestion)
        .options(selectinload(ModifiedQuestion.references))
        .where(
            ModifiedQuestion.deleted_at.is_(None),
            ModifiedQuestion.is_archived.is_(False),
        )
        .order_by(ModifiedQuestion.created_at.desc())
    )
    if status != "all":
        stmt = stmt.where(ModifiedQuestion.status == status)
    if q and q.strip():
        kw = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                ModifiedQuestion.question_code.ilike(kw),
                ModifiedQuestion.question_latex.ilike(kw),
                ModifiedQuestion.topic.ilike(kw),
            )
        )
    if category_id is not None:
        stmt = stmt.where(ModifiedQuestion.category_id == category_id)
    if topic and topic.strip():
        stmt = stmt.where(ModifiedQuestion.topic.ilike(f"%{topic.strip()}%"))
    if difficulty and difficulty.strip():
        stmt = stmt.where(ModifiedQuestion.difficulty == difficulty.strip())
    if verification_status and verification_status.strip():
        stmt = stmt.where(ModifiedQuestion.verification_status == verification_status.strip())

    items = list(db.scalars(stmt).all())
    return _serialize_modified(db, items)


@router.patch("/modified-questions/{question_id}", response_model=ModifiedQuestionOut)
def update_modified_question(
    question_id: uuid.UUID,
    payload: ModifiedQuestionUpdate,
    db: Session = Depends(get_db),
) -> ModifiedQuestionOut:
    """Edit a modified question and optionally re-run SymPy verification."""
    item = _load_modified_or_404(db, question_id)
    data = payload.model_dump(exclude_unset=True)
    ver_expr = data.pop("verification_expression", None)

    for field, value in data.items():
        setattr(item, field, value)

    if ver_expr is not None:
        ver = verify_question_math(
            verification_expression=ver_expr,
            correct_answer=item.correct_answer,
            options=item.options_json,
            question_type=item.question_type,
        )
        item.verification_status = ver.status
        item.verification_notes = ver.notes
        params = dict(item.generation_params_json or {})
        params["verification_expression"] = ver_expr
        item.generation_params_json = params

    db.commit()
    reloaded = _load_modified_or_404(db, question_id)
    return _serialize_modified(db, [reloaded])[0]


@router.post("/modified-questions/bulk-decision")
def bulk_decide_modified_questions(
    payload: BulkModifiedDecisionRequest, db: Session = Depends(get_db)
) -> dict[str, int]:
    """Approve, reject, or archive multiple modified questions at once (Approve All support)."""
    items = list(
        db.scalars(
            select(ModifiedQuestion).where(ModifiedQuestion.id.in_(payload.question_ids))
        ).all()
    )
    if not items:
        raise HTTPException(status_code=404, detail="No matching modified questions found.")

    for item in items:
        if payload.action == "archive":
            item.is_archived = True
            item.status = "archived"
        elif payload.action == "approve":
            item.status = "approved"
        elif payload.action == "reject":
            item.status = "rejected"
        else:
            item.status = "pending_review"

    db.commit()
    return {"updated_count": len(items)}


@router.post("/modified-questions/{question_id}/decision", response_model=ModifiedQuestionOut)
def decide_modified_question(
    question_id: uuid.UUID,
    payload: ModifiedDecisionRequest,
    db: Session = Depends(get_db),
) -> ModifiedQuestionOut:
    """Approve, reject, or archive a modified question."""
    item = _load_modified_or_404(db, question_id)
    if payload.action == "archive":
        item.is_archived = True
        item.status = "archived"
    elif payload.action == "approve":
        item.status = "approved"
    elif payload.action == "reject":
        item.status = "rejected"
    else:
        item.status = "pending_review"

    db.commit()
    reloaded = _load_modified_or_404(db, question_id)
    return _serialize_modified(db, [reloaded])[0]


@router.delete("/modified-questions/{question_id}", status_code=204)
def delete_modified_question(question_id: uuid.UUID, db: Session = Depends(get_db)) -> None:
    """Move a modified question to Recycle Bin (soft delete)."""
    item = db.get(ModifiedQuestion, question_id)
    if not item or item.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Modified question not found.")
    item.deleted_at = datetime.now(timezone.utc)
    db.commit()
