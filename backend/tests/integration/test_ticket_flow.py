from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker

from app.ai.types import AIModelAttempt, AIResult
from app.core.database import Base, get_db
from app.core.security import hash_password
from app.features.auth.models import User
from app.features.tasks.models import AIModelCallLog
from app.features.tickets.models import AICorrection
from app.features.tickets.schemas import TicketClassificationOutput
from app.main import create_app


class FakeClassificationEngine:
    def run(self, *args, **kwargs) -> AIResult:
        return AIResult(
            data=TicketClassificationOutput(
                category="refund",
                department="after_sales",
                priority="medium",
                confidence=0.91,
                reason="Refund eligibility verified.",
                needs_review=False,
            ),
            model="fake-fast-model",
            latency_ms=1,
            attempts=[
                AIModelAttempt(
                    model="fake-fast-model",
                    latency_ms=1,
                    raw_output='{"category":"refund"}',
                    validation_status="succeeded",
                )
            ],
        )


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
        f"sqlite:///{tmp_path / 'ticket-flow.db'}",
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
    from app.features.tickets.api import get_ai_engine

    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_ai_engine] = FakeClassificationEngine
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_agent_can_complete_auditable_ticket_classification_and_correction(
    client: TestClient, db_session: Session
) -> None:
    admin = User(username="integration-admin", password_hash=hash_password("Admin123!"), role="admin")
    agent = User(username="integration-agent", password_hash=hash_password("Agent123!"), role="agent")
    db_session.add_all([admin, agent])
    db_session.commit()

    login = client.post(
        "/api/v1/auth/login",
        json={"username": "integration-agent", "password": "Agent123!"},
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    created = client.post(
        "/api/v1/tickets",
        headers=headers,
        json={"title": "Refund request", "description": "Order X-1 was not refunded.", "channel": "web"},
    )
    assert created.status_code == 201
    ticket_id = created.json()["id"]

    queued = client.post(f"/api/v1/tickets/{ticket_id}/classify", headers=headers)
    assert queued.status_code == 200
    task_id = queued.json()["task_id"]

    task = client.get(f"/api/v1/tasks/{task_id}", headers=headers)
    assert task.status_code == 200
    assert task.json()["status"] == "completed"

    corrected = client.patch(
        f"/api/v1/tickets/{ticket_id}/classification",
        headers=headers,
        json={
            "category": "technical",
            "department": "technical_support",
            "priority": "high",
            "confidence": 0.87,
            "reason": "Agent confirmed a checkout defect.",
            "needs_review": True,
        },
    )
    assert corrected.status_code == 200
    assert corrected.json()["category"] == "technical"
    assert db_session.scalar(select(func.count()).select_from(AIModelCallLog)) == 1
    assert db_session.scalar(select(func.count()).select_from(AICorrection)) >= 1
