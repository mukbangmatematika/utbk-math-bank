"""AI usage monitoring, budget guard, and dynamic model routing configuration routes."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import require_admin
from app.models.system import AIUsageLog, SystemSetting
from app.schemas.ocr import AISettingsUpdate, AIUsageSummaryOut, UsageBreakdownItem
from app.services.ai.pricing import get_monthly_spend_usd
from app.services.ai.registry import get_ai_routing_config

router = APIRouter(prefix="/ai", tags=["AI Usage & Settings"])


@router.get("/usage", response_model=AIUsageSummaryOut)
def get_ai_usage(db: Session = Depends(get_db)) -> AIUsageSummaryOut:
    """Return current month AI token consumption, spend vs budget, breakdowns, and recent logs."""
    settings = get_settings()
    cfg = get_ai_routing_config(db)
    monthly_spend = get_monthly_spend_usd(db)
    monthly_budget = float(cfg["monthly_budget_usd"])
    util_pct = round((monthly_spend / monthly_budget) * 100.0, 2) if monthly_budget > 0 else 0.0

    now = datetime.now(timezone.utc)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    token_sums = db.execute(
        select(
            func.coalesce(func.sum(AIUsageLog.input_tokens), 0),
            func.coalesce(func.sum(AIUsageLog.output_tokens), 0),
        ).where(AIUsageLog.created_at >= month_start)
    ).one()

    quota_count = (
        db.scalar(
            select(func.count(AIUsageLog.id)).where(
                AIUsageLog.created_at >= month_start,
                AIUsageLog.status == "quota_exceeded",
            )
        )
        or 0
    )
    error_count = (
        db.scalar(
            select(func.count(AIUsageLog.id)).where(
                AIUsageLog.created_at >= month_start,
                AIUsageLog.status == "error",
            )
        )
        or 0
    )

    task_rows = db.execute(
        select(
            AIUsageLog.task_type,
            func.count(AIUsageLog.id),
            func.coalesce(func.sum(AIUsageLog.input_tokens), 0),
            func.coalesce(func.sum(AIUsageLog.output_tokens), 0),
            func.coalesce(func.sum(AIUsageLog.estimated_cost_usd), 0.0),
        )
        .where(AIUsageLog.created_at >= month_start)
        .group_by(AIUsageLog.task_type)
        .order_by(func.sum(AIUsageLog.estimated_cost_usd).desc())
    ).all()

    model_rows = db.execute(
        select(
            AIUsageLog.model_name,
            func.count(AIUsageLog.id),
            func.coalesce(func.sum(AIUsageLog.input_tokens), 0),
            func.coalesce(func.sum(AIUsageLog.output_tokens), 0),
            func.coalesce(func.sum(AIUsageLog.estimated_cost_usd), 0.0),
        )
        .where(AIUsageLog.created_at >= month_start)
        .group_by(AIUsageLog.model_name)
        .order_by(func.sum(AIUsageLog.estimated_cost_usd).desc())
    ).all()

    recent_logs = list(
        db.scalars(select(AIUsageLog).order_by(AIUsageLog.created_at.desc()).limit(25)).all()
    )

    return AIUsageSummaryOut(
        gemini_api_configured=bool(settings.gemini_api_key.strip()),
        ocr_model=str(cfg["ocr_model"]),
        reasoning_model=str(cfg["reasoning_model"]),
        monthly_budget_usd=monthly_budget,
        current_monthly_spend_usd=monthly_spend,
        budget_utilization_pct=util_pct,
        total_input_tokens=int(token_sums[0] or 0),
        total_output_tokens=int(token_sums[1] or 0),
        quota_exceeded_count=int(quota_count),
        error_count=int(error_count),
        by_task=[
            UsageBreakdownItem(
                label=row[0],
                calls=int(row[1]),
                input_tokens=int(row[2]),
                output_tokens=int(row[3]),
                estimated_cost_usd=round(float(row[4]), 6),
            )
            for row in task_rows
        ],
        by_model=[
            UsageBreakdownItem(
                label=row[0],
                calls=int(row[1]),
                input_tokens=int(row[2]),
                output_tokens=int(row[3]),
                estimated_cost_usd=round(float(row[4]), 6),
            )
            for row in model_rows
        ],
        recent_logs=recent_logs,
    )


@router.patch("/settings", response_model=AIUsageSummaryOut, dependencies=[Depends(require_admin)])
def update_ai_settings(
    payload: AISettingsUpdate, db: Session = Depends(get_db)
) -> AIUsageSummaryOut:
    """Update AI model names or monthly spending cap without restarting or rebuilding."""
    cfg = get_ai_routing_config(db)
    if payload.ocr_model is not None:
        cfg["ocr_model"] = payload.ocr_model.strip()
    if payload.reasoning_model is not None:
        cfg["reasoning_model"] = payload.reasoning_model.strip()
    if payload.monthly_budget_usd is not None:
        cfg["monthly_budget_usd"] = float(payload.monthly_budget_usd)

    row = db.get(SystemSetting, "ai_routing")
    if row is None:
        db.add(SystemSetting(key="ai_routing", value_json=cfg))
    else:
        row.value_json = cfg
    db.commit()
    return get_ai_usage(db=db)
