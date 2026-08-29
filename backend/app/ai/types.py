from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field


class AIRequest(BaseModel):
    task_type: str
    text: str
    metadata: dict[str, Any] = Field(default_factory=dict)


MAX_AUDIT_RAW_OUTPUT_LENGTH = 4_000


class AIModelAttempt(BaseModel):
    """One model invocation, safe to store in the ticket audit trail."""

    model: str
    latency_ms: int
    raw_output: str | None = None
    raw_output_truncated: bool = False
    raw_output_original_length: int | None = None
    validation_status: Literal[
        "succeeded", "gateway_error", "invalid_json", "validation_error", "low_confidence"
    ]
    failure_reason: str | None = None
    escalated: bool = False
    escalation_reason: str | None = None


class AIResult(BaseModel):
    data: Any
    model: str
    latency_ms: int
    escalated: bool = False
    escalation_reason: str | None = None
    attempts: list[AIModelAttempt] = Field(default_factory=list)


class ModelGateway(Protocol):
    def generate(self, model: str, prompt: str) -> str:
        """Return a complete, non-streaming model response."""
