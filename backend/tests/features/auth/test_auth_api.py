from collections.abc import Generator
import os
from pathlib import Path
import subprocess
import sys

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.database import Base, get_db
from app.core.security import create_access_token, hash_password
from app.features.auth.models import User
from app.features.auth.service import create_user
from app.main import create_app


@pytest.fixture(autouse=True)
def configured_jwt_secret(monkeypatch: pytest.MonkeyPatch) -> Generator[None, None, None]:
    monkeypatch.setenv("JWT_SECRET", "test-jwt-secret-with-at-least-thirty-two-characters")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def db_session(tmp_path) -> Generator[Session, None, None]:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'auth.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    testing_session = sessionmaker(bind=engine)
    session = testing_session()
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
def admin_user(db_session: Session) -> User:
    return create_user(
        db_session,
        username="admin",
        password="Admin123!",
        role="admin",
    )


@pytest.fixture
def disabled_user(db_session: Session) -> User:
    user = User(
        username="disabled",
        password_hash=hash_password("Admin123!"),
        role="agent",
        is_active=False,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def test_login_returns_bearer_token(client: TestClient, admin_user: User):

    response = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "Admin123!"},
    )

    assert response.status_code == 200
    token = response.json()["access_token"]
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.json()["role"] == "admin"


def test_login_rejects_unknown_users_and_invalid_passwords(
    client: TestClient, admin_user: User
):
    unknown_user = client.post(
        "/api/v1/auth/login",
        json={"username": "missing", "password": "Admin123!"},
    )
    invalid_password = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "incorrect"},
    )

    assert unknown_user.status_code == invalid_password.status_code == 401
    assert unknown_user.json() == invalid_password.json()


def test_me_rejects_an_invalid_bearer_token(client: TestClient):
    response = client.get(
        "/api/v1/auth/me", headers={"Authorization": "Bearer invalid"}
    )

    assert response.status_code == 401


def test_me_rejects_a_signed_token_without_an_expiry(
    client: TestClient, admin_user: User
):
    token = jwt.encode(
        {"sub": str(admin_user.id)},
        get_settings().jwt_secret,
        algorithm="HS256",
    )

    response = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401


def test_token_creation_requires_a_configured_jwt_secret(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.delenv("JWT_SECRET", raising=False)
    get_settings.cache_clear()

    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        create_access_token("1")


def test_me_rejects_a_disabled_user(client: TestClient, disabled_user: User):
    token = create_access_token(str(disabled_user.id))

    response = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401


def test_create_user_rejects_roles_outside_admin_and_agent(db_session: Session):
    with pytest.raises(ValueError, match="role"):
        create_user(
            db_session,
            username="supervisor",
            password="Admin123!",
            role="supervisor",  # type: ignore[arg-type]
        )


def test_database_rejects_roles_outside_admin_and_agent(db_session: Session):
    db_session.add(
        User(
            username="database-supervisor",
            password_hash=hash_password("Admin123!"),
            role="supervisor",  # type: ignore[arg-type]
        )
    )

    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_create_admin_script_runs_without_pythonpath():
    backend_directory = Path(__file__).resolve().parents[3]
    environment = os.environ.copy()
    environment.pop("PYTHONPATH", None)

    result = subprocess.run(
        [sys.executable, "scripts/create_admin.py", "--help"],
        cwd=backend_directory,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "--username" in result.stdout
