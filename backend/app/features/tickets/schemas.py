from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.ai.prompts.ticket import TicketClassificationOutput


class TicketCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=5000)
    channel: str = Field(min_length=1, max_length=50)


class TicketResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    channel: str
    created_by_user_id: int
    category: str | None
    department: str | None
    priority: str | None
    confidence: float | None
    reason: str | None
    needs_review: bool | None
    classification_version: int
    created_at: datetime
    updated_at: datetime


class TicketPageResponse(BaseModel):
    items: list[TicketResponse]
    total: int
    page: int
    page_size: int


class ClassificationTaskResponse(BaseModel):
    task_id: int
    status: str


class ModelCallLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    model: str
    latency_ms: int
    escalated: bool
    escalation_reason: str | None
    validation_status: str
    failure_reason: str | None
    raw_output: str | None = None
    raw_output_truncated: bool | None = None
    raw_output_original_length: int | None = None


class TaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_id: int
    task_type: str
    status: str
    error_message: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    model_calls: list[ModelCallLogResponse] = Field(default_factory=list)


class CorrectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_id: int
    field_name: str
    old_value: Any
    new_value: Any
    corrected_by_user_id: int
    corrected_at: datetime
