"""Provider-agnostic AI interfaces and custom exceptions."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class ProviderNotConfiguredError(RuntimeError):
    """Raised when an AI provider lacks required API credentials."""


class QuotaExhaustedError(RuntimeError):
    """Raised when an AI provider returns rate/quota exhaustion (HTTP 429 / RESOURCE_EXHAUSTED)."""


@dataclass
class ExtractedDiagramRegion:
    """Normalized [ymin, xmin, ymax, xmax] (0-1000) bounding box for a non-LaTeX diagram."""

    figure_label: str
    image_index: int
    box_2d: list[int]
    caption: str | None = None


@dataclass
class ExtractedQuestionItem:
    """Structured representation of one mathematical question extracted from images."""

    question_number: str | None
    question_latex: str
    options: dict[str, str] = field(default_factory=dict)
    question_type: str = "mcq_5"
    suggested_category_slug: str | None = None
    suggested_topic: str | None = None
    suggested_subtopic: str | None = None
    suggested_difficulty: str = "medium"
    confidence: float = 0.9
    diagrams: list[ExtractedDiagramRegion] = field(default_factory=list)


@dataclass
class VisionOCRResponse:
    """Result returned by any Vision OCR provider."""

    questions: list[ExtractedQuestionItem]
    raw_payload: dict[str, Any]
    input_tokens: int
    output_tokens: int
    model_name: str
    provider_name: str


class VisionAIProvider(ABC):
    """Abstract interface for Vision-Language OCR providers."""

    provider_name: str

    @abstractmethod
    def extract_questions_from_images(
        self,
        image_paths: list[Path],
        system_prompt: str,
        user_prompt: str,
        model_name: str,
    ) -> VisionOCRResponse:
        """Send one or more images to a multimodal model and return structured LaTeX questions."""
