import json
from time import perf_counter
from typing import Any

from pydantic import BaseModel, ValidationError

from app.ai.ollama_client import ModelGatewayError
from app.ai.prompts.ticket import build_ticket_classification_prompt
from app.ai.router import ComplexityRouter
from app.ai.types import (
    MAX_AUDIT_RAW_OUTPUT_LENGTH,
    AIModelAttempt,
    AIRequest,
    AIResult,
    ModelGateway,
)


class AIProcessingError(RuntimeError):
    """Bounded, domain-level failure safe to persist on an AI task."""

    code = "ai_processing_failed"

    def __init__(
        self, *, model: str, reason: str, attempts: list[AIModelAttempt] | None = None
    ) -> None:
        self.model = model
        self.reason = reason
        self.attempts = attempts or []
        super().__init__(f"AI processing failed using {model}: {reason}")

    def to_persistence_message(self, limit: int = 500) -> str:
        return str(self)[:limit]


class _AttemptError(RuntimeError):
    def __init__(self, reason: str, attempt: AIModelAttempt) -> None:
        self.reason = reason
        self.attempt = attempt
        super().__init__(reason)


class AIEngine:
    """Run a typed AI task with at most one fast-to-main escalation."""

    def __init__(self, gateway: ModelGateway, router: ComplexityRouter | None = None) -> None:
        self.gateway = gateway
        self.router = router or ComplexityRouter()

    def run(self, request: AIRequest, output_type: type[BaseModel]) -> AIResult:
        started_at = perf_counter()
        initial_model = self.router.choose(request)
        prompt = self._build_prompt(request)
        attempts: list[AIModelAttempt] = []

        try:
            data, attempt = self._attempt(initial_model, prompt, output_type)
            attempts.append(attempt)
        except _AttemptError as first_error:
            attempts.append(first_error.attempt)
            if initial_model != self.router.fast_model:
                raise AIProcessingError(
                    model=initial_model, reason=first_error.reason, attempts=attempts
                ) from first_error

            first_error.attempt.escalated = True
            first_error.attempt.escalation_reason = first_error.reason
            try:
                data, attempt = self._attempt(self.router.main_model, prompt, output_type)
                attempt.escalated = True
                attempt.escalation_reason = first_error.reason
                attempts.append(attempt)
            except _AttemptError as main_error:
                main_error.attempt.escalated = True
                main_error.attempt.escalation_reason = first_error.reason
                attempts.append(main_error.attempt)
                raise AIProcessingError(
                    model=self.router.main_model,
                    reason=main_error.reason,
                    attempts=attempts,
                ) from main_error
            return self._result(
                data=data,
                model=self.router.main_model,
                started_at=started_at,
                escalated=True,
                escalation_reason=first_error.reason,
                attempts=attempts,
            )

        return self._result(
            data=data,
            model=initial_model,
            started_at=started_at,
            escalated=False,
            escalation_reason=None,
            attempts=attempts,
        )

    def _attempt(
        self, model: str, prompt: str, output_type: type[BaseModel]
    ) -> tuple[BaseModel, AIModelAttempt]:
        started_at = perf_counter()
        try:
            raw = self.gateway.generate(model, prompt)
        except ModelGatewayError as exc:
            raise self._attempt_error("gateway_error", model, started_at) from exc
        except Exception as exc:
            raise self._attempt_error("gateway_error", model, started_at) from exc

        if not isinstance(raw, str):
            raise self._attempt_error("invalid_json", model, started_at)
        safe_raw, raw_output_truncated, raw_output_original_length = self._audit_raw_output(raw)

        try:
            parsed = json.loads(_extract_json_object(raw))
        except (TypeError, ValueError, json.JSONDecodeError) as exc:
            raise self._attempt_error(
                "invalid_json",
                model,
                started_at,
                safe_raw,
                raw_output_truncated,
                raw_output_original_length,
            ) from exc
        if not isinstance(parsed, dict):
            raise self._attempt_error(
                "invalid_json",
                model,
                started_at,
                safe_raw,
                raw_output_truncated,
                raw_output_original_length,
            )

        try:
            data = output_type.model_validate(parsed)
        except ValidationError as exc:
            raise self._attempt_error(
                "validation_error",
                model,
                started_at,
                safe_raw,
                raw_output_truncated,
                raw_output_original_length,
            ) from exc

        confidence = getattr(data, "confidence", None)
        if confidence is not None and (
            isinstance(confidence, bool) or not isinstance(confidence, (int, float))
        ):
            raise self._attempt_error(
                "validation_error",
                model,
                started_at,
                safe_raw,
                raw_output_truncated,
                raw_output_original_length,
            )
        if confidence is not None and confidence < 0.70:
            raise self._attempt_error(
                "low_confidence",
                model,
                started_at,
                safe_raw,
                raw_output_truncated,
                raw_output_original_length,
            )
        return data, AIModelAttempt(
            model=model,
            latency_ms=self._latency_ms(started_at),
            raw_output=safe_raw,
            raw_output_truncated=raw_output_truncated,
            raw_output_original_length=raw_output_original_length,
            validation_status="succeeded",
        )

    @classmethod
    def _attempt_error(
        cls,
        reason: str,
        model: str,
        started_at: float,
        raw_output: str | None = None,
        raw_output_truncated: bool = False,
        raw_output_original_length: int | None = None,
    ) -> _AttemptError:
        return _AttemptError(
            reason,
            AIModelAttempt(
                model=model,
                latency_ms=cls._latency_ms(started_at),
                raw_output=raw_output,
                raw_output_truncated=raw_output_truncated,
                raw_output_original_length=raw_output_original_length,
                validation_status=reason,
                failure_reason=reason,
            ),
        )

    @staticmethod
    def _latency_ms(started_at: float) -> int:
        return int((perf_counter() - started_at) * 1000)

    @staticmethod
    def _audit_raw_output(raw: str) -> tuple[str, bool, int]:
        original_length = len(raw)
        return (
            raw[:MAX_AUDIT_RAW_OUTPUT_LENGTH],
            original_length > MAX_AUDIT_RAW_OUTPUT_LENGTH,
            original_length,
        )

    @staticmethod
    def _build_prompt(request: AIRequest) -> str:
        if request.task_type in {"ticket", "ticket_classification"}:
            return build_ticket_classification_prompt(request.text)
        return request.text

    @staticmethod
    def _result(
        *,
        data: BaseModel,
        model: str,
        started_at: float,
        escalated: bool,
        escalation_reason: str | None,
        attempts: list[AIModelAttempt],
    ) -> AIResult:
        return AIResult(
            data=data,
            model=model,
            latency_ms=int((perf_counter() - started_at) * 1000),
            escalated=escalated,
            escalation_reason=escalation_reason,
            attempts=attempts,
        )


def _extract_json_object(raw: str) -> str:
    """Accept only a bare JSON object or one complete markdown JSON fence."""
    if not isinstance(raw, str):
        raise ValueError("model output must be text")
    text = raw.strip()
    if text.startswith("```"):
        first_newline = text.find("\n")
        if first_newline == -1:
            raise ValueError("incomplete code fence")
        opening = text[:first_newline].strip().casefold()
        if opening not in {"```", "```json"} or not text.endswith("```"):
            raise ValueError("invalid JSON code fence")
        text = text[first_newline + 1 : -3].strip()
    if not (text.startswith("{") and text.endswith("}")):
        raise ValueError("model output must contain exactly one JSON object")
    return text
