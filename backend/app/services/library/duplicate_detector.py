"""Near-duplicate question detection using normalized text and token/shingle similarity."""

from collections import Counter
import math
import re
import uuid

from app.models.question import OriginalQuestion


def normalize_math_text(text: str) -> str:
    """Normalize LaTeX/Indonesian text for fair similarity comparison."""
    cleaned = (text or "").lower()
    cleaned = re.sub(r"\\(left|right|displaystyle|text|mathrm)\b", " ", cleaned)
    cleaned = re.sub(r"[^a-z0-9]+", " ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def _shingles(normalized: str, k: int = 3) -> Counter[str]:
    tokens = normalized.split()
    if len(tokens) < k:
        return Counter(tokens)
    return Counter(" ".join(tokens[i : i + k]) for i in range(len(tokens) - k + 1))


def _cosine_similarity(c1: Counter[str], c2: Counter[str]) -> float:
    if not c1 or not c2:
        return 0.0
    common = set(c1.keys()) & set(c2.keys())
    dot = sum(c1[k] * c2[k] for k in common)
    norm1 = math.sqrt(sum(v * v for v in c1.values()))
    norm2 = math.sqrt(sum(v * v for v in c2.values()))
    if norm1 == 0 or norm2 == 0:
        return 0.0
    return dot / (norm1 * norm2)


def find_duplicate_pairs(
    questions: list[OriginalQuestion],
    threshold: float = 0.72,
    target_question_id: uuid.UUID | None = None,
) -> list[dict]:
    """Detect exact and near-duplicate question pairs above similarity threshold."""
    prepared: list[tuple[OriginalQuestion, str, Counter[str], Counter[str]]] = []
    for q in questions:
        norm = normalize_math_text(q.question_latex)
        unigrams = Counter(norm.split())
        trigrams = _shingles(norm, k=3)
        prepared.append((q, norm, unigrams, trigrams))

    matches: list[dict] = []
    n = len(prepared)
    for i in range(n):
        q1, norm1, uni1, tri1 = prepared[i]
        for j in range(i + 1, n):
            q2, norm2, uni2, tri2 = prepared[j]
            if target_question_id and target_question_id not in (q1.id, q2.id):
                continue

            if not norm1 or not norm2:
                continue

            if norm1 == norm2:
                score = 1.0
            else:
                uni_sim = _cosine_similarity(uni1, uni2)
                tri_sim = _cosine_similarity(tri1, tri2)
                score = round(0.45 * uni_sim + 0.55 * tri_sim, 4)

            if score >= threshold:
                matches.append(
                    {
                        "question_a": {
                            "id": str(q1.id),
                            "question_code": q1.question_code,
                            "year": q1.year,
                            "topic": q1.topic,
                            "question_latex": q1.question_latex,
                        },
                        "question_b": {
                            "id": str(q2.id),
                            "question_code": q2.question_code,
                            "year": q2.year,
                            "topic": q2.topic,
                            "question_latex": q2.question_latex,
                        },
                        "similarity": round(score, 4),
                        "match_type": "exact_normalized" if score >= 0.99 else "near_duplicate",
                    }
                )

    matches.sort(key=lambda m: m["similarity"], reverse=True)
    return matches
