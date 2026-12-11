"""Selective RAG retriever that fetches only the most relevant approved reference questions."""

from collections import Counter
import math
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.question import OriginalQuestion
from app.services.library.duplicate_detector import normalize_math_text


def _token_cosine(q_tokens: Counter[str], doc_tokens: Counter[str]) -> float:
    if not q_tokens or not doc_tokens:
        return 0.0
    common = set(q_tokens) & set(doc_tokens)
    dot = sum(q_tokens[t] * doc_tokens[t] for t in common)
    n1 = math.sqrt(sum(v * v for v in q_tokens.values()))
    n2 = math.sqrt(sum(v * v for v in doc_tokens.values()))
    return dot / (n1 * n2) if n1 and n2 else 0.0


def retrieve_reference_questions(
    db: Session,
    category_id: uuid.UUID | None = None,
    topic: str | None = None,
    subtopic: str | None = None,
    difficulty: str | None = None,
    question_type: str | None = None,
    reference_year: int | None = None,
    reference_document_id: uuid.UUID | None = None,
    max_examples: int = 6,
) -> list[tuple[OriginalQuestion, float]]:
    """Retrieve up to `max_examples` approved OriginalQuestions relevant to the user's request.

    Never sends the entire library to the AI model.
    """
    stmt = select(OriginalQuestion).where(
        OriginalQuestion.status == "approved",
        OriginalQuestion.is_archived.is_(False),
    )
    if category_id is not None:
        stmt = stmt.where(OriginalQuestion.category_id == category_id)
    if reference_year is not None:
        stmt = stmt.where(OriginalQuestion.year == reference_year)
    if reference_document_id is not None:
        stmt = stmt.where(OriginalQuestion.source_document_id == reference_document_id)

    candidates = list(db.scalars(stmt).all())

    # If strict filters yielded zero candidates, broaden by dropping year/document constraints
    if not candidates and (reference_year is not None or reference_document_id is not None):
        broad_stmt = select(OriginalQuestion).where(
            OriginalQuestion.status == "approved",
            OriginalQuestion.is_archived.is_(False),
        )
        if category_id is not None:
            broad_stmt = broad_stmt.where(OriginalQuestion.category_id == category_id)
        candidates = list(db.scalars(broad_stmt).all())

    query_text = " ".join(filter(None, [topic, subtopic, difficulty, question_type]))
    query_tokens = Counter(normalize_math_text(query_text).split())

    scored: list[tuple[OriginalQuestion, float]] = []
    for q in candidates:
        score = 0.2  # base score for approved question in matching section
        if topic and q.topic and topic.strip().lower() in q.topic.lower():
            score += 0.40
        if subtopic and q.subtopic and subtopic.strip().lower() in q.subtopic.lower():
            score += 0.25
        if difficulty and q.difficulty == difficulty:
            score += 0.15
        if question_type and q.question_type == question_type:
            score += 0.10
        if reference_year and q.year == reference_year:
            score += 0.15

        doc_text = " ".join(
            filter(None, [q.topic, q.subtopic, q.question_latex, " ".join(q.tags_json or [])])
        )
        doc_tokens = Counter(normalize_math_text(doc_text).split())
        score += 0.35 * _token_cosine(query_tokens, doc_tokens)
        scored.append((q, round(min(score, 1.0), 4)))

    scored.sort(key=lambda pair: pair[1], reverse=True)
    return scored[: max(1, min(max_examples, 10))]
