"""AI model configuration resolver and provider factory."""

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.system import SystemSetting
from app.services.ai.base import VisionAIProvider
from app.services.ai.gemini_provider import GeminiVisionProvider


def get_ai_routing_config(db: Session) -> dict[str, object]:
    """Load current AI model routing & budget settings from DB with .env fallback."""
    settings = get_settings()
    row = db.get(SystemSetting, "ai_routing")
    saved = row.value_json if (row and isinstance(row.value_json, dict)) else {}
    return {
        "ocr_model": str(saved.get("ocr_model") or settings.ai_default_ocr_model),
        "reasoning_model": str(saved.get("reasoning_model") or settings.ai_default_reasoning_model),
        "monthly_budget_usd": float(saved.get("monthly_budget_usd", settings.ai_monthly_budget_usd)),
    }


def resolve_ocr_model_name(db: Session, tier: str = "economical", explicit_model: str | None = None) -> str:
    """Resolve model name from tier ('economical' | 'high_accuracy') or explicit override."""
    if explicit_model:
        return explicit_model.strip()
    cfg = get_ai_routing_config(db)
    if tier == "high_accuracy":
        return str(cfg["reasoning_model"])
    return str(cfg["ocr_model"])


def get_vision_provider() -> VisionAIProvider:
    """Factory returning the active VisionAIProvider (easy to swap in tests or future providers)."""
    return GeminiVisionProvider()
