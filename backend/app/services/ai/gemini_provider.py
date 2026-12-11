"""Google Gemini Vision OCR provider using the official google-genai SDK."""

import json
from pathlib import Path
from typing import Any

from google import genai
from google.genai import types
from google.genai.errors import APIError
from PIL import Image
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.services.ai.base import (
    ExtractedDiagramRegion,
    ExtractedQuestionItem,
    ProviderNotConfiguredError,
    QuotaExhaustedError,
    VisionAIProvider,
    VisionOCRResponse,
)


class _DiagramSchema(BaseModel):
    figure_label: str = Field(description="Label such as fig_1, fig_2")
    image_index: int = Field(default=0, description="0-based index of the input image")
    box_2d: list[int] = Field(
        description="Normalized [ymin, xmin, ymax, xmax] coordinates on 0..1000 scale"
    )
    caption: str | None = None


class _QuestionSchema(BaseModel):
    question_number: str | None = None
    question_latex: str
    options: dict[str, str] = Field(default_factory=dict)
    question_type: str = "mcq_5"
    suggested_category_slug: str | None = None
    suggested_topic: str | None = None
    suggested_subtopic: str | None = None
    suggested_difficulty: str = "medium"
    confidence: float = 0.9
    diagrams: list[_DiagramSchema] = Field(default_factory=list)


class _OCRBatchSchema(BaseModel):
    questions: list[_QuestionSchema]


class GeminiVisionProvider(VisionAIProvider):
    """Multimodal mathematical OCR implementation backed by Gemini Developer API."""

    provider_name = "gemini"

    def __init__(self, api_key: str | None = None) -> None:
        settings = get_settings()
        self.api_key = (api_key if api_key is not None else settings.gemini_api_key).strip()

    def extract_questions_from_images(
        self,
        image_paths: list[Path],
        system_prompt: str,
        user_prompt: str,
        model_name: str,
    ) -> VisionOCRResponse:
        if not self.api_key:
            raise ProviderNotConfiguredError(
                "GEMINI_API_KEY is not configured in backend/.env. Add your Google AI Studio API key first."
            )

        client = genai.Client(api_key=self.api_key)
        contents: list[Any] = [user_prompt]
        opened_images: list[Image.Image] = []
        try:
            for path in image_paths:
                img = Image.open(path)
                opened_images.append(img)
                contents.append(img)

            response = client.models.generate_content(
                model=model_name,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    temperature=0.1,
                    response_mime_type="application/json",
                    response_schema=_OCRBatchSchema,
                ),
            )
        except APIError as exc:
            msg = str(exc)
            if "429" in msg or "RESOURCE_EXHAUSTED" in msg or "quota" in msg.lower():
                raise QuotaExhaustedError(f"Gemini API quota exhausted: {msg}") from exc
            raise
        finally:
            for img in opened_images:
                img.close()

        raw_text = response.text or "{}"
        parsed: dict[str, Any] = json.loads(raw_text)
        questions = [
            ExtractedQuestionItem(
                question_number=q.get("question_number"),
                question_latex=q.get("question_latex", ""),
                options=q.get("options") or {},
                question_type=q.get("question_type") or "mcq_5",
                suggested_category_slug=q.get("suggested_category_slug"),
                suggested_topic=q.get("suggested_topic"),
                suggested_subtopic=q.get("suggested_subtopic"),
                suggested_difficulty=q.get("suggested_difficulty") or "medium",
                confidence=float(q.get("confidence") or 0.85),
                diagrams=[
                    ExtractedDiagramRegion(
                        figure_label=d.get("figure_label", f"fig_{idx + 1}"),
                        image_index=int(d.get("image_index", 0)),
                        box_2d=[int(v) for v in (d.get("box_2d") or [])],
                        caption=d.get("caption"),
                    )
                    for idx, d in enumerate(q.get("diagrams") or [])
                ],
            )
            for q in (parsed.get("questions") or [])
        ]

        usage = getattr(response, "usage_metadata", None)
        input_tokens = int(getattr(usage, "prompt_token_count", 0) or 0)
        output_tokens = int(getattr(usage, "candidates_token_count", 0) or 0)

        return VisionOCRResponse(
            questions=questions,
            raw_payload=parsed,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            model_name=model_name,
            provider_name=self.provider_name,
        )
