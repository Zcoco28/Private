from concurrent.futures import ThreadPoolExecutor
from threading import Event

import httpx
import pytest
from fastapi import Depends
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import create_app


class ClosingGateway:
    def __init__(self):
        self.closed = False

    def close(self):
        self.closed = True


def test_health_reports_api_ready():
    with TestClient(create_app()) as client:
        response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_app_lifespan_shares_one_ai_engine_and_closes_gateway(monkeypatch):
    from app.ai.ollama_client import OllamaClient
    from app.features.tickets.api import get_ai_engine

    gateway = ClosingGateway()
    monkeypatch.setattr(OllamaClient, "from_settings", lambda settings: gateway)
    app = create_app()

    @app.get("/engine-id")
    def engine_id(engine=Depends(get_ai_engine)):
        return {"id": id(engine)}

    with TestClient(app) as client:
        first = client.get("/engine-id").json()
        second = client.get("/engine-id").json()
        assert first == second
        assert gateway.closed is False

    assert gateway.closed is True


def test_shared_lifespan_gateway_enforces_concurrency_across_requests(monkeypatch):
    from app.ai.ollama_client import OllamaClient
    from app.features.tickets.api import get_ai_engine

    first_entered = Event()
    release_first = Event()
    second_entered = Event()
    call_count = 0

    def handler(request):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            first_entered.set()
            assert release_first.wait(timeout=2)
        else:
            second_entered.set()
        return httpx.Response(200, json={"response": "{}"})

    gateway = OllamaClient(
        "http://ollama.test",
        max_concurrency=1,
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    monkeypatch.setattr(OllamaClient, "from_settings", lambda settings: gateway)
    app = create_app()

    @app.get("/generate")
    def generate(engine=Depends(get_ai_engine)):
        return {"result": engine.gateway.generate("model", "prompt")}

    with TestClient(app) as client, ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(client.get, "/generate")
        assert first_entered.wait(timeout=1)
        second = executor.submit(client.get, "/generate")
        assert second_entered.wait(timeout=0.1) is False
        release_first.set()
        assert first.result(timeout=2).status_code == 200
        assert second.result(timeout=2).status_code == 200

    assert second_entered.is_set()


def test_stale_task_threshold_must_be_positive():
    from app.core.config import Settings

    with pytest.raises(ValidationError):
        Settings(ai_task_stale_after_seconds=0)
