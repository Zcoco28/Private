from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Event

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.ai.engine import AIEngine
from app.ai.router import ComplexityRouter
from app.ai.types import AIResult
from app.core.database import Base, get_db
from app.core.security import create_access_token, hash_password
from app.features.auth.models import User
from app.features.tickets.schemas import TicketClassificationOutput
from app.main import create_app


class FailingEngine:
    def run(self, *args, **kwargs):
        raise RuntimeError("model unavailable")


class LongFailingEngine:
    def run(self, *args, **kwargs):
        raise RuntimeError("x" * 1000)


class SuccessfulEngine:
    def __init__(self):
        self.calls = 0

    def run(self, *args, **kwargs):
        self.calls += 1
        return AIResult(
            data=TicketClassificationOutput(
                category="refund",
                department="after_sales",
                priority="medium",
                confidence=0.92,
                reason="refund request",
                needs_review=False,
            ),
            model="main-model",
            latency_ms=17,
            escalated=True,
            escalation_reason="low_confidence",
            attempts=[
                {
                    "model": "main-model",
                    "latency_ms": 17,
                    "raw_output": "raw-returned-by-model",
                    "validation_status": "succeeded",
                    "escalated": True,
                    "escalation_reason": "low_confidence",
                }
            ],
        )


class FakeGateway:
    def __init__(self, outputs: list[str]):
        self.outputs = outputs

    def generate(self, model: str, prompt: str) -> str:
        return self.outputs.pop(0)


@pytest.fixture(autouse=True)
def configured_jwt_secret(monkeypatch) -> Generator[None, None, None]:
    from app.core.config import get_settings

    monkeypatch.setenv("JWT_SECRET", "test-jwt-secret-with-at-least-thirty-two-characters")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def db_session(tmp_path) -> Generator[Session, None, None]:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'tickets.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    session = factory()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


@pytest.fixture
def client(db_session: Session) -> Generator[TestClient, None, None]:
    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def agent_headers(db_session: Session) -> dict[str, str]:
    user = User(
        username="agent",
        password_hash=hash_password("Agent123!"),
        role="agent",
    )
    db_session.add(user)
    db_session.commit()
    return {"Authorization": f"Bearer {create_access_token(str(user.id))}"}


@pytest.fixture
def admin_headers(db_session: Session) -> dict[str, str]:
    user = User(
        username="admin",
        password_hash=hash_password("Admin123!"),
        role="admin",
    )
    db_session.add(user)
    db_session.commit()
    return {"Authorization": f"Bearer {create_access_token(str(user.id))}"}


def set_engine(client: TestClient, engine: object) -> None:
    from app.features.tickets.api import get_ai_engine

    client.app.dependency_overrides[get_ai_engine] = lambda: engine


def create_ticket(client: TestClient, headers: dict[str, str]) -> int:
    response = client.post(
        "/api/v1/tickets",
        headers=headers,
        json={"title": "退款", "description": "订单 A1 未退款", "channel": "web"},
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_ticket_survives_failed_ai_task(client, agent_headers, monkeypatch):
    set_engine(client, FailingEngine())
    ticket_id = create_ticket(client, agent_headers)
    task = client.post(
        f"/api/v1/tickets/{ticket_id}/classify", headers=agent_headers
    ).json()
    assert client.get(
        f"/api/v1/tasks/{task['task_id']}", headers=agent_headers
    ).json()["status"] == "failed"
    assert client.get(f"/api/v1/tickets/{ticket_id}", headers=agent_headers).status_code == 200


def test_completed_task_persists_classification_and_auditable_model_metadata(
    client, agent_headers, admin_headers
):
    set_engine(client, SuccessfulEngine())
    ticket_id = create_ticket(client, agent_headers)

    task_id = client.post(
        f"/api/v1/tickets/{ticket_id}/classify", headers=agent_headers
    ).json()["task_id"]

    ticket = client.get(f"/api/v1/tickets/{ticket_id}", headers=agent_headers).json()
    agent_task = client.get(f"/api/v1/tasks/{task_id}", headers=agent_headers).json()
    admin_task = client.get(f"/api/v1/tasks/{task_id}", headers=admin_headers).json()
    assert ticket["category"] == "refund"
    assert agent_task["status"] == "completed"
    assert agent_task["model_calls"] == [
        {
            "model": "main-model",
                "latency_ms": 17,
                "escalated": True,
                "escalation_reason": "low_confidence",
                "validation_status": "succeeded",
        }
    ]
    assert admin_task["model_calls"][0]["raw_output"] == "raw-returned-by-model"


def test_manual_correction_records_old_new_values_and_editor(
    client, agent_headers, db_session
):
    from app.features.tickets.models import AICorrection

    ticket_id = create_ticket(client, agent_headers)
    response = client.patch(
        f"/api/v1/tickets/{ticket_id}/classification",
        headers=agent_headers,
        json={
            "category": "technical",
            "department": "technical_support",
            "priority": "high",
            "confidence": 0.8,
            "reason": "manual correction",
            "needs_review": True,
        },
    )

    corrections = db_session.query(AICorrection).filter_by(ticket_id=ticket_id).all()
    assert response.status_code == 200
    assert response.json()["category"] == "technical"
    assert {item.field_name for item in corrections} == {
        "category",
        "department",
        "priority",
        "confidence",
        "reason",
        "needs_review",
    }
    assert all(item.old_value is None for item in corrections)
    assert {item.corrected_by_user_id for item in corrections} == {1}


def test_failed_task_error_message_is_bounded(client, agent_headers, admin_headers):
    set_engine(client, LongFailingEngine())
    ticket_id = create_ticket(client, agent_headers)

    task_id = client.post(
        f"/api/v1/tickets/{ticket_id}/classify", headers=agent_headers
    ).json()["task_id"]
    task = client.get(f"/api/v1/tasks/{task_id}", headers=admin_headers).json()

    assert task["status"] == "failed"
    assert len(task["error_message"]) == 500


def test_failed_task_exposes_safe_error_to_agent_and_detail_to_admin(
    client, agent_headers, admin_headers
):
    set_engine(client, FailingEngine())
    ticket_id = create_ticket(client, agent_headers)
    task_id = client.post(
        f"/api/v1/tickets/{ticket_id}/classify", headers=agent_headers
    ).json()["task_id"]

    agent_task = client.get(f"/api/v1/tasks/{task_id}", headers=agent_headers).json()
    admin_task = client.get(f"/api/v1/tasks/{task_id}", headers=admin_headers).json()

    assert agent_task["error_message"] == "Classification failed. Please retry."
    assert admin_task["error_message"] == "model unavailable"


def test_failed_validation_attempts_are_audited_and_raw_output_is_admin_only(
    client, agent_headers, admin_headers
):
    set_engine(
        client,
        AIEngine(
            FakeGateway(["not-json", "also-not-json"]),
            ComplexityRouter(fast_model="fast-model", main_model="main-model"),
        ),
    )
    ticket_id = create_ticket(client, agent_headers)

    task_id = client.post(
        f"/api/v1/tickets/{ticket_id}/classify", headers=agent_headers
    ).json()["task_id"]
    agent_task = client.get(f"/api/v1/tasks/{task_id}", headers=agent_headers).json()
    admin_task = client.get(f"/api/v1/tasks/{task_id}", headers=admin_headers).json()

    assert agent_task["status"] == "failed"
    assert [log["validation_status"] for log in agent_task["model_calls"]] == [
        "invalid_json",
        "invalid_json",
    ]
    assert [log["failure_reason"] for log in agent_task["model_calls"]] == [
        "invalid_json",
        "invalid_json",
    ]
    assert all("raw_output" not in log for log in agent_task["model_calls"])
    assert all("raw_output_truncated" not in log for log in agent_task["model_calls"])
    assert all("raw_output_original_length" not in log for log in agent_task["model_calls"])
    assert [log["raw_output"] for log in admin_task["model_calls"]] == [
        "not-json",
        "also-not-json",
    ]
    assert admin_task["model_calls"][0]["escalation_reason"] == "invalid_json"
    assert admin_task["model_calls"][0]["raw_output_truncated"] is False
    assert admin_task["model_calls"][0]["raw_output_original_length"] == len("not-json")


def test_admin_task_log_explicitly_marks_truncated_raw_output(client, agent_headers, admin_headers):
    from app.ai.types import MAX_AUDIT_RAW_OUTPUT_LENGTH

    raw = "x" * (MAX_AUDIT_RAW_OUTPUT_LENGTH + 7)
    set_engine(
        client,
        AIEngine(
            FakeGateway([raw, "not-json"]),
            ComplexityRouter(fast_model="fast-model", main_model="main-model"),
        ),
    )
    ticket_id = create_ticket(client, agent_headers)

    task_id = client.post(
        f"/api/v1/tickets/{ticket_id}/classify", headers=agent_headers
    ).json()["task_id"]
    admin_log = client.get(f"/api/v1/tasks/{task_id}", headers=admin_headers).json()[
        "model_calls"
    ][0]

    assert admin_log["raw_output"] == raw[:MAX_AUDIT_RAW_OUTPUT_LENGTH]
    assert admin_log["raw_output_truncated"] is True
    assert admin_log["raw_output_original_length"] == len(raw)


def test_queue_reuses_pending_and_running_task_then_retries_terminal_task(
    db_session, client, agent_headers
):
    from app.features.tasks.models import AITask
    from app.features.tickets.service import queue_classification

    ticket_id = create_ticket(client, agent_headers)
    first = queue_classification(db_session, ticket_id)
    second = queue_classification(db_session, ticket_id)
    first.task.status = "running"
    db_session.commit()
    third = queue_classification(db_session, ticket_id)
    first.task.status = "failed"
    db_session.commit()
    retry = queue_classification(db_session, ticket_id)

    assert first.created is True
    assert second.created is third.created is False
    assert first.task.id == second.task.id == third.task.id
    assert retry.created is True
    assert retry.task.id != first.task.id
    assert db_session.query(AITask).filter_by(ticket_id=ticket_id).count() == 2


def test_classify_endpoint_reuses_existing_pending_task(client, agent_headers, db_session):
    from app.features.tasks.models import AITask

    set_engine(client, SuccessfulEngine())
    ticket_id = create_ticket(client, agent_headers)
    existing = AITask(ticket_id=ticket_id, status="pending")
    db_session.add(existing)
    db_session.commit()

    response = client.post(f"/api/v1/tickets/{ticket_id}/classify", headers=agent_headers)

    assert response.status_code == 200
    assert response.json()["task_id"] == existing.id
    db_session.refresh(existing)
    assert existing.status == "completed"
    assert db_session.query(AITask).filter_by(ticket_id=ticket_id).count() == 1


def test_existing_pending_task_is_rescheduled_and_claimed_once(
    client, agent_headers, db_session
):
    from app.features.tasks.models import AITask

    set_engine(client, SuccessfulEngine())
    ticket_id = create_ticket(client, agent_headers)
    existing = AITask(ticket_id=ticket_id, status="pending")
    db_session.add(existing)
    db_session.commit()

    response = client.post(f"/api/v1/tickets/{ticket_id}/classify", headers=agent_headers)
    db_session.refresh(existing)

    assert response.status_code == 200
    assert existing.status == "completed"


def test_atomic_claim_prevents_duplicate_worker_run(db_session, client, agent_headers):
    from app.features.tickets.service import process_ticket_classification, queue_classification

    ticket_id = create_ticket(client, agent_headers)
    queued = queue_classification(db_session, ticket_id)
    engine = SuccessfulEngine()

    process_ticket_classification(queued.task.id, db_session.get_bind(), engine)
    process_ticket_classification(queued.task.id, db_session.get_bind(), engine)

    assert engine.calls == 1


def test_stale_running_task_is_recovered_for_later_classify(
    client, agent_headers, db_session
):
    from datetime import datetime, timedelta, timezone
    from app.features.tasks.models import AITask

    set_engine(client, SuccessfulEngine())
    ticket_id = create_ticket(client, agent_headers)
    stale_time = datetime.now(timezone.utc) - timedelta(hours=1)
    stale = AITask(
        ticket_id=ticket_id,
        status="running",
        started_at=stale_time,
        updated_at=stale_time,
    )
    db_session.add(stale)
    db_session.commit()

    client.post(f"/api/v1/tickets/{ticket_id}/classify", headers=agent_headers)
    db_session.refresh(stale)

    assert stale.status == "completed"


@pytest.mark.parametrize("old_resumes", ["before_new_completion", "after_new_completion"])
def test_recovered_task_lease_discards_obsolete_worker_result_and_audit(
    db_session, client, agent_headers, old_resumes
):
    from app.features.tasks.models import AITask, AIModelCallLog
    from app.features.tickets.repository import get_ticket
    from app.features.tickets.service import process_ticket_classification, queue_classification

    ticket_id = create_ticket(client, agent_headers)
    queued = queue_classification(db_session, ticket_id)
    old_entered = Event()
    release_old = Event()

    class BlockingOldEngine(SuccessfulEngine):
        def run(self, *args, **kwargs):
            old_entered.set()
            assert release_old.wait(timeout=3)
            result = super().run(*args, **kwargs)
            result.data = result.data.model_copy(
                update={"category": "technical", "reason": "obsolete lease"}
            )
            result.attempts[0].model = "obsolete-worker"
            return result

    class NewLeaseEngine(SuccessfulEngine):
        def run(self, *args, **kwargs):
            result = super().run(*args, **kwargs)
            result.data = result.data.model_copy(
                update={"category": "refund", "reason": "current lease"}
            )
            result.attempts[0].model = "current-worker"
            return result

    with ThreadPoolExecutor(max_workers=2) as executor:
        old_future = executor.submit(
            process_ticket_classification,
            queued.task.id,
            db_session.get_bind(),
            BlockingOldEngine(),
        )
        assert old_entered.wait(timeout=2)

        db_session.expire_all()
        task = db_session.get(AITask, queued.task.id)
        old_lease = task.lease_generation
        stale_time = datetime.now(timezone.utc) - timedelta(hours=1)
        task.started_at = stale_time
        task.updated_at = stale_time
        db_session.commit()

        recovered = queue_classification(db_session, ticket_id)
        assert recovered.task.status == "pending"
        assert recovered.task.lease_generation > old_lease
        recovered_lease = recovered.task.lease_generation

        if old_resumes == "before_new_completion":
            release_old.set()
            old_future.result(timeout=3)
            process_ticket_classification(
                queued.task.id, db_session.get_bind(), NewLeaseEngine()
            )
        else:
            process_ticket_classification(
                queued.task.id, db_session.get_bind(), NewLeaseEngine()
            )
            release_old.set()
            old_future.result(timeout=3)

    db_session.expire_all()
    task = db_session.get(AITask, queued.task.id)
    ticket = get_ticket(db_session, ticket_id)
    logs = db_session.query(AIModelCallLog).filter_by(task_id=task.id).all()

    assert task.status == "completed"
    assert task.lease_generation > recovered_lease
    assert ticket.category == "refund"
    assert ticket.reason == "current lease"
    assert [log.model for log in logs] == ["current-worker"]


def test_stale_recovery_compare_and_swap_does_not_reset_renewed_lease(
    db_session, client, agent_headers
):
    from app.features.tasks.models import AITask
    from app.features.tickets.repository import recover_stale_classification_task

    ticket_id = create_ticket(client, agent_headers)
    stale_time = datetime.now(timezone.utc) - timedelta(hours=1)
    task = AITask(
        ticket_id=ticket_id,
        status="running",
        lease_generation=4,
        started_at=stale_time,
        updated_at=stale_time,
    )
    db_session.add(task)
    db_session.commit()

    observed_lease = task.lease_generation
    observed_updated_at = task.updated_at
    concurrent = sessionmaker(bind=db_session.get_bind())()
    try:
        renewed_at = datetime.now(timezone.utc)
        concurrent.query(AITask).filter_by(id=task.id).update(
            {"lease_generation": 5, "updated_at": renewed_at}
        )
        concurrent.commit()
    finally:
        concurrent.close()

    recovered = recover_stale_classification_task(
        db_session,
        task.id,
        observed_lease=observed_lease,
        observed_updated_at=observed_updated_at,
    )
    db_session.expire_all()
    current = db_session.get(AITask, task.id)

    assert recovered is False
    assert current.status == "running"
    assert current.lease_generation == 5


def test_human_correction_wins_when_ai_finishes_later(db_session, client, agent_headers):
    from app.features.tickets.repository import get_ticket
    from app.features.tickets.service import (
        apply_classification_correction,
        process_ticket_classification,
        queue_classification,
    )

    ticket_id = create_ticket(client, agent_headers)
    queued = queue_classification(db_session, ticket_id)

    class CorrectingEngine(SuccessfulEngine):
        def run(self, *args, **kwargs):
            other = sessionmaker(bind=db_session.get_bind())()
            try:
                ticket = get_ticket(other, ticket_id)
                apply_classification_correction(
                    other,
                    ticket,
                    TicketClassificationOutput(
                        category="technical",
                        department="technical_support",
                        priority="high",
                        confidence=0.99,
                        reason="human correction",
                        needs_review=False,
                    ),
                    1,
                )
            finally:
                other.close()
            return super().run(*args, **kwargs)

    process_ticket_classification(queued.task.id, db_session.get_bind(), CorrectingEngine())
    db_session.expire_all()

    assert get_ticket(db_session, ticket_id).category == "technical"


def test_queue_recovers_from_active_task_unique_index_race(db_session, client, agent_headers, monkeypatch):
    from app.features.tasks.models import AITask
    from app.features.tickets.service import queue_classification

    ticket_id = create_ticket(client, agent_headers)
    concurrent_session = sessionmaker(bind=db_session.get_bind())()
    original_commit = db_session.commit
    concurrent_task_id: int | None = None

    def collide_once():
        nonlocal concurrent_task_id
        if concurrent_task_id is None:
            concurrent_task = AITask(ticket_id=ticket_id, status="pending")
            concurrent_session.add(concurrent_task)
            concurrent_session.commit()
            concurrent_task_id = concurrent_task.id
        original_commit()

    monkeypatch.setattr(db_session, "commit", collide_once)
    try:
        result = queue_classification(db_session, ticket_id)
    finally:
        concurrent_session.close()

    assert result.created is False
    assert result.task.id == concurrent_task_id
    assert db_session.query(AITask).filter_by(ticket_id=ticket_id).count() == 1


def test_tasks_endpoint_requires_authentication(client):
    assert client.get("/api/v1/tasks/1").status_code == 401


def test_list_tickets_requires_auth_and_returns_descending_paginated_results(
    client, agent_headers
):
    first_id = create_ticket(client, agent_headers)
    second_id = create_ticket(client, agent_headers)

    assert client.get("/api/v1/tickets").status_code == 401
    response = client.get("/api/v1/tickets?page=1&page_size=1", headers=agent_headers)

    assert response.status_code == 200
    assert response.json()["total"] == 2
    assert response.json()["page"] == 1
    assert response.json()["page_size"] == 1
    assert [ticket["id"] for ticket in response.json()["items"]] == [second_id]
    assert first_id != second_id
