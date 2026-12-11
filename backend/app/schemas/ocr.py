"""Pydantic schemas for OCR estimation, job execution, and AI usage settings."""

from datetime import datetime
from typing import Literal
import uuid

from pydantic import BaseModel, ConfigDict, Field


class OCREstimateRequest(BaseModel):
    file_ids: list[uuid.UUID]
    mode: Literal["per_page", "multi_image_single_question"] = "per_page"
    model_tier: Literal["economical", "high_accuracy"] = "economical"
    explicit_model: str | None = None


class OCREstimateResponse(BaseModel):
    mode: str
    model_name: str
    total_files: int
    total_units: int
    cached_units: int
    uncached_units: int
    estimated_input_tokens: int
    estimated_output_tokens: int
    estimated_cost_usd: float
    current_monthly_spend_usd: float
    monthly_budget_usd: float
    within_budget: bool


class OCRRunRequest(OCREstimateRequest):
    bypass_cache: bool = False


class OCRJobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    document_id: uuid.UUID | None
    mode: str
    model_name: str
    status: str
    total_units: int
    processed_units: int
    extracted_questions_count: int
    estimated_cost_usd: float
    actual_cost_usd: float
    error_message: str | None
    created_at: datetime
    updated_at: datetime


class AIUsageLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    task_type: str
    provider: str
    model_name: str
    input_tokens: int
    output_tokens: int
    estimated_cost_usd: float
    status: str
    error_message: str | None
    created_at: datetime


class AISettingsUpdate(BaseModel):
    ocr_model: str | None = Field(default=None, min_length=2, max_length=100)
    reasoning_model: str | None = Field(default=None, min_length=2, max_length=100)
    monthly_budget_usd: float | None = Field(default=None, ge=0.0, le=10000.0)


class UsageBreakdownItem(BaseModel):
    label: str
    calls: int
    input_tokens: int
    output_tokens: int
    estimated_cost_usd: float


class AIUsageSummaryOut(BaseModel):
    gemini_api_configured: bool
    ocr_model: str
    reasoning_model: str
    monthly_budget_usd: float
    current_monthly_spend_usd: float
    budget_utilization_pct: float = 0.0
    total_input_tokens: int
    total_output_tokens: int
    quota_exceeded_count: int = 0
    error_count: int = 0
    by_task: list[UsageBreakdownItem] = []
    by_model: list[UsageBreakdownItem] = []
    recent_logs: list[AIUsageLogOut]
