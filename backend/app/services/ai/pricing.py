"""Model pricing catalog, pre-flight cost estimation, and monthly budget guard."""

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.system import AIUsageLog, SystemSetting

# Approximate reference USD rates per 1M tokens (editable without code rebuilds via SystemSetting)
DEFAULT_MODEL_PRICING_PER_1M: dict[str, dict[str, float]] = {
    "gemini-2.5-flash": {"input_per_1m": 0.15, "output_per_1m": 0.60},
    "gemini-2.5-pro": {"input_per_1m": 1.25, "output_per_1m": 10.00},
    "gemini-2.0-flash": {"input_per_1m": 0.10, "output_per_1m": 0.40},
}

ESTIMATED_INPUT_TOKENS_PER_IMAGE = 1400
ESTIMATED_OUTPUT_TOKENS_PER_UNIT = 900


def get_model_rates(model_name: str) -> tuple[float, float]:
    """Return (input_usd_per_1m, output_usd_per_1m) for a model name."""
    if model_name in DEFAULT_MODEL_PRICING_PER_1M:
        entry = DEFAULT_MODEL_PRICING_PER_1M[model_name]
        return entry["input_per_1m"], entry["output_per_1m"]
    if "pro" in model_name.lower():
        return 1.25, 10.00
    return 0.15, 0.60


def calculate_token_cost_usd(model_name: str, input_tokens: int, output_tokens: int) -> float:
    """Compute estimated USD cost from exact token counts."""
    in_rate, out_rate = get_model_rates(model_name)
    cost = (input_tokens / 1_000_000) * in_rate + (output_tokens / 1_000_000) * out_rate
    return round(cost, 6)


def estimate_ocr_batch_cost(
    model_name: str, num_images: int, num_units: int
) -> dict[str, float | int | str]:
    """Estimate tokens and USD cost before executing an OCR job."""
    est_in = num_images * ESTIMATED_INPUT_TOKENS_PER_IMAGE
    est_out = num_units * ESTIMATED_OUTPUT_TOKENS_PER_UNIT
    est_cost = calculate_token_cost_usd(model_name, est_in, est_out)
    return {
        "model_name": model_name,
        "estimated_input_tokens": est_in,
        "estimated_output_tokens": est_out,
        "estimated_cost_usd": est_cost,
    }


def get_monthly_spend_usd(db: Session) -> float:
    """Sum estimated USD spend for the current calendar month."""
    now = datetime.now(timezone.utc)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    total = db.scalar(
        select(func.coalesce(func.sum(AIUsageLog.estimated_cost_usd), 0.0)).where(
            AIUsageLog.created_at >= month_start
        )
    )
    return round(float(total or 0.0), 6)


def get_monthly_budget_limit_usd(db: Session) -> float:
    """Fetch configured monthly budget limit from SystemSetting or .env."""
    row = db.get(SystemSetting, "ai_routing")
    if row and isinstance(row.value_json, dict) and "monthly_budget_usd" in row.value_json:
        return float(row.value_json["monthly_budget_usd"])
    return float(get_settings().ai_monthly_budget_usd)


def check_budget_allows(db: Session, additional_estimated_usd: float) -> tuple[bool, float, float]:
    """Return (allowed, current_spend, monthly_limit)."""
    current = get_monthly_spend_usd(db)
    limit = get_monthly_budget_limit_usd(db)
    if limit <= 0:
        return True, current, limit
    return (current + additional_estimated_usd) <= limit, current, limit
