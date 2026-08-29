import json
from concurrent.futures import ThreadPoolExecutor
from threading import Event, Lock

import httpx
import pytest
from pydantic import BaseModel

from app.ai.engine import AIEngine, AIProcessingError
from app.ai.ollama_client import (
    ModelGatewayError,
    ModelGatewayTimeout,
    OllamaClient,
)
from app.ai.prompts.ticket import TicketClassificationOutput
from app.ai.router import ComplexityRouter
from app.ai.types import MAX_AUDIT_RAW_OUTPUT_LENGTH, AIRequest
from app.core.config import Settings


VALID_TICKET = {
    "category": "refund",
    "department": "after_sales",
    "priority": "medium",
    "confidence": 0.91,
    "reason": "明确退款",
    "needs_review": False,
}


class FakeGateway:
    def __init__(self, outputs: list[object]):
        self.outputs = outputs
        self.calls: list[tuple[str, str]] = []

    def generate(self, model: str, prompt: str) -> str:
        self.calls.append((model, prompt))
        output = self.outputs.pop(0)
        if isinstance(output, Exception):
            raise output
        return str(output)


class SummaryOutput(BaseModel):
    summary: str


@pytest.fixture
def ticket_request() -> AIRequest:
    return AIRequest(task_type="ticket_classification", text="我要退款")


def test_invalid_fast_output_escalates_once_to_main_model(ticket_request: AIRequest):
    gateway = FakeGateway(["not-json", json.dumps(VALID_TICKET)])
    engine = AIEngine(gateway, ComplexityRouter())

    result = engine.run(ticket_request, TicketClassificationOutput)

    assert result.model == "qwen2.5:7b"
    assert result.escalated is True
    assert result.escalation_reason == "invalid_json"
    assert result.data.category == "refund"
    assert [model for model, _ in gateway.calls] == ["qwen2:0.5b", "qwen2.5:7b"]
    assert isinstance(result.latency_ms, int)


def test_low_confidence_fast_output_escalates(ticket_request: AIRequest):
    low_confidence = {**VALID_TICKET, "confidence": 0.69}
    gateway = FakeGateway([json.dumps(low_confidence), json.dumps(VALID_TICKET)])
    engine = AIEngine(gateway, ComplexityRouter())

    result = engine.run(ticket_request, TicketClassificationOutput)

    assert result.escalated is True
    assert result.escalation_reason == "low_confidence"
    assert len(gateway.calls) == 2


def test_invalid_label_from_fast_model_escalates(ticket_request: AIRequest):
    invalid_label = {**VALID_TICKET, "category": "invented"}
    gateway = FakeGateway([json.dumps(invalid_label), json.dumps(VALID_TICKET)])
    engine = AIEngine(gateway, ComplexityRouter())

    result = engine.run(ticket_request, TicketClassificationOutput)

    assert result.escalated is True
    assert result.escalation_reason == "validation_error"


@pytest.mark.parametrize(
    "invalid_output",
    [
        "Here is the result: " + json.dumps(VALID_TICKET),
        json.dumps(VALID_TICKET) + " trailing text",
        json.dumps(VALID_TICKET) + json.dumps(VALID_TICKET),
    ],
    ids=["prefix", "suffix", "multiple_objects"],
)
def test_non_bare_fast_json_escalates(
    ticket_request: AIRequest, invalid_output: str
):
    gateway = FakeGateway([invalid_output, json.dumps(VALID_TICKET)])
    engine = AIEngine(gateway, ComplexityRouter())

    result = engine.run(ticket_request, TicketClassificationOutput)

    assert result.escalated is True
    assert result.escalation_reason == "invalid_json"


def test_complete_json_markdown_fence_is_accepted(ticket_request: AIRequest):
    gateway = FakeGateway([f"```json\n{json.dumps(VALID_TICKET)}\n```"])
    engine = AIEngine(gateway, ComplexityRouter())

    result = engine.run(ticket_request, TicketClassificationOutput)

    assert result.escalated is False


def test_main_model_failure_raises_persistable_domain_error(ticket_request: AIRequest):
    gateway = FakeGateway(["not-json", RuntimeError("connection lost")])
    engine = AIEngine(gateway, ComplexityRouter())

    with pytest.raises(AIProcessingError) as caught:
        engine.run(ticket_request, TicketClassificationOutput)

    assert caught.value.code == "ai_processing_failed"
    assert caught.value.model == "qwen2.5:7b"
    assert len(gateway.calls) == 2
    assert len(caught.value.to_persistence_message()) <= 500


def test_failed_attempts_retain_bounded_raw_model_output_for_auditing(
    ticket_request: AIRequest,
):
    gateway = FakeGateway(["not-json", "also-not-json"])
    engine = AIEngine(gateway, ComplexityRouter())

    with pytest.raises(AIProcessingError) as caught:
        engine.run(ticket_request, TicketClassificationOutput)

    attempts = caught.value.attempts
    assert [(attempt.model, attempt.validation_status) for attempt in attempts] == [
        ("qwen2:0.5b", "invalid_json"),
        ("qwen2.5:7b", "invalid_json"),
    ]
    assert attempts[0].raw_output == "not-json"
    assert attempts[0].escalated is True
    assert attempts[0].escalation_reason == "invalid_json"
    assert attempts[1].raw_output == "also-not-json"
    assert attempts[1].failure_reason == "invalid_json"


def test_non_string_gateway_output_is_recorded_as_an_invalid_audited_attempt(
    ticket_request: AIRequest,
):
    class NonStringGateway:
        def generate(self, model: str, prompt: str):
            return {"unexpected": "object"}

    gateway = NonStringGateway()
    engine = AIEngine(gateway, ComplexityRouter())

    with pytest.raises(AIProcessingError) as caught:
        engine.run(ticket_request, TicketClassificationOutput)

    assert [attempt.validation_status for attempt in caught.value.attempts] == [
        "invalid_json",
        "invalid_json",
    ]
    assert [attempt.raw_output for attempt in caught.value.attempts] == [None, None]


@pytest.mark.parametrize(
    ("output", "expected_status", "expected_raw"),
    [
        (ModelGatewayError("offline"), "gateway_error", None),
        ({**VALID_TICKET, "category": "invented"}, "validation_error", True),
        ({**VALID_TICKET, "confidence": 0.1}, "low_confidence", True),
    ],
)
def test_failed_attempt_audit_status_covers_gateway_and_validation_failures(
    ticket_request: AIRequest, output: object, expected_status: str, expected_raw: bool | None
):
    serialized = output if isinstance(output, Exception) else json.dumps(output)
    gateway = FakeGateway([serialized, serialized])
    engine = AIEngine(gateway, ComplexityRouter())

    with pytest.raises(AIProcessingError) as caught:
        engine.run(ticket_request, TicketClassificationOutput)

    first_attempt = caught.value.attempts[0]
    assert first_attempt.validation_status == expected_status
    assert first_attempt.failure_reason == expected_status
    if expected_raw is None:
        assert first_attempt.raw_output is None
    else:
        assert (first_attempt.raw_output is not None) is expected_raw


def test_attempt_audit_raw_output_is_bounded(ticket_request: AIRequest):
    gateway = FakeGateway(["x" * (MAX_AUDIT_RAW_OUTPUT_LENGTH + 1), "not-json"])
    engine = AIEngine(gateway, ComplexityRouter())

    with pytest.raises(AIProcessingError) as caught:
        engine.run(ticket_request, TicketClassificationOutput)

    assert len(caught.value.attempts[0].raw_output) == MAX_AUDIT_RAW_OUTPUT_LENGTH


def test_attempt_audit_marks_untruncated_raw_output(ticket_request: AIRequest):
    gateway = FakeGateway(["not-json", "also-not-json"])
    engine = AIEngine(gateway, ComplexityRouter())

    with pytest.raises(AIProcessingError) as caught:
        engine.run(ticket_request, TicketClassificationOutput)

    attempt = caught.value.attempts[0]
    assert attempt.raw_output_truncated is False
    assert attempt.raw_output_original_length == len("not-json")


def test_attempt_audit_marks_and_measures_truncated_raw_output(ticket_request: AIRequest):
    original = "x" * (MAX_AUDIT_RAW_OUTPUT_LENGTH + 9)
    gateway = FakeGateway([original, "not-json"])
    engine = AIEngine(gateway, ComplexityRouter())

    with pytest.raises(AIProcessingError) as caught:
        engine.run(ticket_request, TicketClassificationOutput)

    attempt = caught.value.attempts[0]
    assert attempt.raw_output == original[:MAX_AUDIT_RAW_OUTPUT_LENGTH]
    assert attempt.raw_output_truncated is True
    assert attempt.raw_output_original_length == len(original)


def test_main_routed_request_is_not_retried(ticket_request: AIRequest):
    request = ticket_request.model_copy(update={"metadata": {"force_main": True}})
    gateway = FakeGateway(["not-json"])
    engine = AIEngine(gateway, ComplexityRouter())

    with pytest.raises(AIProcessingError):
        engine.run(request, TicketClassificationOutput)

    assert [model for model, _ in gateway.calls] == ["qwen2.5:7b"]


def test_non_classification_output_does_not_require_a_confidence_field():
    gateway = FakeGateway(['{"summary": "已处理"}'])
    engine = AIEngine(gateway, ComplexityRouter())
    request = AIRequest(task_type="summary", text="请总结这条反馈")

    result = engine.run(request, SummaryOutput)

    assert result.data.summary == "已处理"
    assert result.escalated is False


def test_client_posts_non_streaming_deterministic_request():
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"response": "{}"})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    gateway = OllamaClient(base_url="http://ollama.test/", client=client, timeout_seconds=2)

    assert gateway.generate("qwen2:0.5b", "classify") == "{}"

    assert str(requests[0].url) == "http://ollama.test/api/generate"
    assert requests[0].method == "POST"
    assert json.loads(requests[0].content) == {
        "model": "qwen2:0.5b",
        "prompt": "classify",
        "stream": False,
        "options": {"temperature": 0, "num_predict": 256},
    }


def test_default_client_ignores_environment_proxy_settings(monkeypatch):
    captured: dict[str, object] = {}

    class CapturingClient:
        def __init__(self, **kwargs):
            captured.update(kwargs)

        def close(self):
            pass

    monkeypatch.setattr(httpx, "Client", CapturingClient)

    gateway = OllamaClient(base_url="http://localhost:11434")
    gateway.close()

    assert captured["trust_env"] is False


def test_client_converts_httpx_timeout_to_gateway_timeout():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    gateway = OllamaClient(base_url="http://ollama.test", client=client, timeout_seconds=2)

    with pytest.raises(ModelGatewayTimeout):
        gateway.generate("qwen2:0.5b", "classify")


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(503, json={"error": "unavailable"}),
        httpx.Response(200, text="not-json"),
        httpx.Response(200, json={}),
        httpx.Response(200, json={"response": 123}),
    ],
    ids=["http_status", "non_json", "missing_response", "non_string_response"],
)
def test_client_rejects_unusable_gateway_responses(response: httpx.Response):
    client = httpx.Client(transport=httpx.MockTransport(lambda request: response))
    gateway = OllamaClient(base_url="http://ollama.test", client=client)

    with pytest.raises(ModelGatewayError):
        gateway.generate("qwen2:0.5b", "classify")


def test_client_from_settings_limits_transport_concurrency_to_one():
    first_entered = Event()
    release_first = Event()
    second_entered = Event()
    calls = 0
    calls_lock = Lock()

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        with calls_lock:
            calls += 1
            call_number = calls
        if call_number == 1:
            first_entered.set()
            assert release_first.wait(timeout=2)
        else:
            second_entered.set()
        return httpx.Response(200, json={"response": "{}"})

    settings = Settings(ollama_max_concurrency=1)
    client = httpx.Client(transport=httpx.MockTransport(handler))
    gateway = OllamaClient.from_settings(settings, client=client)

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(gateway.generate, "qwen2:0.5b", "first")
        assert first_entered.wait(timeout=1)
        second = executor.submit(gateway.generate, "qwen2:0.5b", "second")
        assert second_entered.wait(timeout=0.1) is False
        release_first.set()
        assert first.result(timeout=1) == "{}"
        assert second.result(timeout=1) == "{}"

    assert second_entered.is_set()
