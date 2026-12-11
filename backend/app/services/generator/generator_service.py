"""Module D orchestration: RAG retrieval, Gemini API generation, Agent JSON import, SymPy check, and provenance."""

from abc import ABC, abstractmethod
from collections import Counter
from dataclasses import dataclass, field
import json
from typing import Any
import uuid

from fastapi import HTTPException
from google import genai
from google.genai import types
from google.genai.errors import APIError
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.category import Category
from app.models.question import ModifiedQuestion, ModifiedQuestionReference, OriginalQuestion
from app.models.system import AIUsageLog
from app.services.ai.base import ProviderNotConfiguredError, QuotaExhaustedError
from app.services.ai.pricing import calculate_token_cost_usd, check_budget_allows
from app.services.ai.registry import get_ai_routing_config
from app.services.generator.prompts import (
    MODIFIED_GENERATOR_SYSTEM_PROMPT,
    build_generation_user_prompt,
)
from app.services.generator.retriever import _token_cosine, retrieve_reference_questions
from app.services.generator.sympy_verifier import verify_question_math
from app.services.library.duplicate_detector import normalize_math_text


@dataclass
class GeneratedQuestionDraft:
    question_latex: str
    options: dict[str, str] = field(default_factory=dict)
    correct_answer: str | None = None
    solution_latex: str | None = None
    verification_expression: str | None = None
    topic: str | None = None
    subtopic: str | None = None
    difficulty: str = "medium"
    question_type: str = "mcq_5"
    concept_analysis: str | None = None


@dataclass
class GenerationResponse:
    questions: list[GeneratedQuestionDraft]
    input_tokens: int
    output_tokens: int
    model_name: str
    provider_name: str


class QuestionGeneratorProvider(ABC):
    provider_name: str

    @abstractmethod
    def generate_questions(
        self, system_prompt: str, user_prompt: str, model_name: str
    ) -> GenerationResponse:
        """Call an LLM to generate structured modified UTBK math questions."""


class _GenQuestionSchema(BaseModel):
    question_latex: str
    options: dict[str, str] = Field(default_factory=dict)
    correct_answer: str | None = None
    solution_latex: str | None = None
    verification_expression: str | None = None
    topic: str | None = None
    subtopic: str | None = None
    difficulty: str = "medium"
    concept_analysis: str | None = None


class _GenBatchSchema(BaseModel):
    questions: list[_GenQuestionSchema]


class GeminiQuestionGeneratorProvider(QuestionGeneratorProvider):
    """Gemini Developer API text reasoning provider for Module D."""

    provider_name = "gemini"

    def __init__(self, api_key: str | None = None) -> None:
        settings = get_settings()
        self.api_key = (api_key if api_key is not None else settings.gemini_api_key).strip()

    def generate_questions(
        self, system_prompt: str, user_prompt: str, model_name: str
    ) -> GenerationResponse:
        if not self.api_key:
            raise ProviderNotConfiguredError(
                "GEMINI_API_KEY belum diisi di backend/.env. Anda dapat menggunakan mode "
                "'Agent-Assisted / Import JSON' tanpa API key atau mengisi GEMINI_API_KEY."
            )

        client = genai.Client(api_key=self.api_key)
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=[user_prompt],
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    temperature=0.6,
                    response_mime_type="application/json",
                    response_schema=_GenBatchSchema,
                ),
            )
        except APIError as exc:
            msg = str(exc)
            if "429" in msg or "RESOURCE_EXHAUSTED" in msg or "quota" in msg.lower():
                raise QuotaExhaustedError(f"Gemini API quota exhausted: {msg}") from exc
            raise

        parsed: dict[str, Any] = json.loads(response.text or "{}")
        items = [
            GeneratedQuestionDraft(
                question_latex=q.get("question_latex", ""),
                options=q.get("options") or {},
                correct_answer=q.get("correct_answer"),
                solution_latex=q.get("solution_latex"),
                verification_expression=q.get("verification_expression"),
                topic=q.get("topic"),
                subtopic=q.get("subtopic"),
                difficulty=q.get("difficulty") or "medium",
                concept_analysis=q.get("concept_analysis"),
            )
            for q in (parsed.get("questions") or [])
        ]

        usage = getattr(response, "usage_metadata", None)
        return GenerationResponse(
            questions=items,
            input_tokens=int(getattr(usage, "prompt_token_count", 0) or 0),
            output_tokens=int(getattr(usage, "candidates_token_count", 0) or 0),
            model_name=model_name,
            provider_name=self.provider_name,
        )


def _max_similarity_to_refs(question_latex: str, refs: list[OriginalQuestion]) -> float:
    if not refs or not question_latex:
        return 0.0
    q_tokens = Counter(normalize_math_text(question_latex).split())
    best = 0.0
    for ref in refs:
        r_tokens = Counter(normalize_math_text(ref.question_latex).split())
        sim = _token_cosine(q_tokens, r_tokens)
        if sim > best:
            best = sim
    return round(best, 4)


def _generate_modified_code(topic: str | None) -> str:
    tag = (topic or "MAT")[:4].upper().replace(" ", "")
    return f"MOD-UTBK-{tag}-{uuid.uuid4().hex[:6].upper()}"


class ModifiedGeneratorService:
    """Orchestrates RAG retrieval, generation/import, SymPy verification, and provenance persistence."""

    def __init__(self, provider: QuestionGeneratorProvider | None = None) -> None:
        self.provider = provider or GeminiQuestionGeneratorProvider()

    def build_retrieval_bundle(
        self,
        db: Session,
        category_id: uuid.UUID | None = None,
        topic: str | None = None,
        subtopic: str | None = None,
        count: int = 3,
        difficulty: str = "medium",
        question_type: str = "mcq_5",
        include_solutions: bool = True,
        include_answer_keys: bool = True,
        reference_year: int | None = None,
        reference_document_id: uuid.UUID | None = None,
        extra_instructions: str | None = None,
    ) -> dict:
        """Retrieve relevant approved examples and build a ready-to-use prompt (works offline/no API key)."""
        refs_with_scores = retrieve_reference_questions(
            db=db,
            category_id=category_id,
            topic=topic,
            subtopic=subtopic,
            difficulty=difficulty,
            question_type=question_type,
            reference_year=reference_year,
            reference_document_id=reference_document_id,
            max_examples=6,
        )
        refs = [q for q, _ in refs_with_scores]
        category = db.get(Category, category_id) if category_id else None

        user_prompt = build_generation_user_prompt(
            references=refs,
            category_name=category.name if category else None,
            topic=topic,
            subtopic=subtopic,
            count=count,
            difficulty=difficulty,
            question_type=question_type,
            include_solutions=include_solutions,
            include_answer_keys=include_answer_keys,
            reference_year=reference_year,
            extra_instructions=extra_instructions,
        )
        return {
            "references": [
                {
                    "id": str(q.id),
                    "question_code": q.question_code,
                    "year": q.year,
                    "topic": q.topic,
                    "difficulty": q.difficulty,
                    "question_latex": q.question_latex,
                    "relevance_score": score,
                }
                for q, score in refs_with_scores
            ],
            "system_prompt": MODIFIED_GENERATOR_SYSTEM_PROMPT,
            "user_prompt": user_prompt,
        }

    def persist_verified_drafts(
        self,
        db: Session,
        drafts: list[GeneratedQuestionDraft],
        reference_questions: list[tuple[OriginalQuestion, float]],
        category_id: uuid.UUID | None,
        default_topic: str | None,
        default_subtopic: str | None,
        default_difficulty: str,
        default_question_type: str,
        generation_params: dict,
        model_used: str,
    ) -> list[ModifiedQuestion]:
        """Run SymPy verification + verbatim check and save into ModifiedQuestion (pending_review)."""
        refs_only = [q for q, _ in reference_questions]
        saved: list[ModifiedQuestion] = []

        for draft in drafts:
            q_type = draft.question_type or default_question_type
            ver = verify_question_math(
                verification_expression=draft.verification_expression,
                correct_answer=draft.correct_answer,
                options=draft.options,
                question_type=q_type,
            )

            max_sim = _max_similarity_to_refs(draft.question_latex, refs_only)
            ver_status = ver.status
            ver_notes = ver.notes
            if max_sim >= 0.80:
                ver_status = "flagged_uncertain"
                ver_notes = (
                    f"[PERINGATAN KEMIRIPAN {int(max_sim * 100)}% dengan soal referensi — "
                    f"pastikan bukan salinan verbatim] {ver_notes}"
                )

            mod_q = ModifiedQuestion(
                question_code=_generate_modified_code(draft.topic or default_topic),
                category_id=category_id,
                subject="Matematika",
                topic=draft.topic or default_topic,
                subtopic=draft.subtopic or default_subtopic,
                question_type=q_type,
                difficulty=draft.difficulty or default_difficulty,
                question_latex=draft.question_latex,
                options_json=draft.options or {},
                correct_answer=draft.correct_answer,
                solution_latex=draft.solution_latex,
                verification_status=ver_status,
                verification_notes=ver_notes,
                status="pending_review",  # Require tutor review before entering approved Modified Library
                generation_params_json={
                    **generation_params,
                    "verification_expression": draft.verification_expression,
                    "concept_analysis": draft.concept_analysis,
                    "max_reference_similarity": max_sim,
                },
                model_used=model_used,
            )
            db.add(mod_q)
            db.flush()

            for ref_q, rel_score in reference_questions:
                db.add(
                    ModifiedQuestionReference(
                        modified_question_id=mod_q.id,
                        original_question_id=ref_q.id,
                        similarity_score=rel_score,
                    )
                )

            saved.append(mod_q)

        db.commit()
        for m in saved:
            db.refresh(m)
        return saved

    def generate_via_api(
        self,
        db: Session,
        category_id: uuid.UUID | None = None,
        topic: str | None = None,
        subtopic: str | None = None,
        count: int = 3,
        difficulty: str = "medium",
        question_type: str = "mcq_5",
        include_solutions: bool = True,
        include_answer_keys: bool = True,
        reference_year: int | None = None,
        reference_document_id: uuid.UUID | None = None,
        extra_instructions: str | None = None,
        explicit_model: str | None = None,
    ) -> list[ModifiedQuestion]:
        """Full automated RAG -> Gemini API -> SymPy Verification pipeline."""
        cfg = get_ai_routing_config(db)
        model_name = (explicit_model or str(cfg["reasoning_model"])).strip()

        est_cost = calculate_token_cost_usd(model_name, 3000, count * 900)
        allowed, current_spend, monthly_limit = check_budget_allows(db, est_cost)
        if not allowed:
            raise HTTPException(
                status_code=402,
                detail=(
                    f"Batas budget AI bulanan (${monthly_limit:.2f}) akan terlampaui "
                    f"(terpakai: ${current_spend:.4f})."
                ),
            )

        refs_with_scores = retrieve_reference_questions(
            db=db,
            category_id=category_id,
            topic=topic,
            subtopic=subtopic,
            difficulty=difficulty,
            question_type=question_type,
            reference_year=reference_year,
            reference_document_id=reference_document_id,
            max_examples=6,
        )
        category = db.get(Category, category_id) if category_id else None
        user_prompt = build_generation_user_prompt(
            references=[q for q, _ in refs_with_scores],
            category_name=category.name if category else None,
            topic=topic,
            subtopic=subtopic,
            count=count,
            difficulty=difficulty,
            question_type=question_type,
            include_solutions=include_solutions,
            include_answer_keys=include_answer_keys,
            reference_year=reference_year,
            extra_instructions=extra_instructions,
        )

        try:
            gen_res = self.provider.generate_questions(
                system_prompt=MODIFIED_GENERATOR_SYSTEM_PROMPT,
                user_prompt=user_prompt,
                model_name=model_name,
            )
        except ProviderNotConfiguredError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except QuotaExhaustedError as exc:
            db.add(
                AIUsageLog(
                    task_type="generate_modified",
                    provider=self.provider.provider_name,
                    model_name=model_name,
                    input_tokens=0,
                    output_tokens=0,
                    estimated_cost_usd=0.0,
                    status="quota_exceeded",
                    error_message=str(exc),
                )
            )
            db.commit()
            raise HTTPException(status_code=429, detail=str(exc)) from exc

        actual_cost = calculate_token_cost_usd(
            model_name, gen_res.input_tokens, gen_res.output_tokens
        )
        db.add(
            AIUsageLog(
                task_type="generate_modified",
                provider=gen_res.provider_name,
                model_name=gen_res.model_name,
                input_tokens=gen_res.input_tokens,
                output_tokens=gen_res.output_tokens,
                estimated_cost_usd=actual_cost,
                status="success",
            )
        )
        db.commit()

        return self.persist_verified_drafts(
            db=db,
            drafts=gen_res.questions,
            reference_questions=refs_with_scores,
            category_id=category_id,
            default_topic=topic,
            default_subtopic=subtopic,
            default_difficulty=difficulty,
            default_question_type=question_type,
            generation_params={
                "count": count,
                "reference_year": reference_year,
                "include_solutions": include_solutions,
                "include_answer_keys": include_answer_keys,
                "source_mode": "gemini_api",
            },
            model_used=gen_res.model_name,
        )
