import importlib.util
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from app.core.database import Base
from app.features.auth.models import User
from app.features.tickets.models import Ticket

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent
SEED_SCRIPT = ROOT / "scripts" / "seed_demo_data.py"


def _load_seed_module():
    spec = importlib.util.spec_from_file_location("seed_demo_data", SEED_SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_documented_backend_migration_and_seed_share_the_same_database(tmp_path):
    database_url = f"sqlite:///{tmp_path / 'demo.db'}"
    env = os.environ | {
        "DATABASE_URL": database_url,
        "JWT_SECRET": "test-jwt-secret-with-at-least-thirty-two-characters",
        "DEMO_ADMIN_PASSWORD": "not-logged-demo-admin-password",
        "DEMO_AGENT_PASSWORD": "not-logged-demo-agent-password",
    }

    migration = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND,
        env=env,
        capture_output=True,
        text=True,
    )
    assert migration.returncode == 0, migration.stderr
    first_seed = subprocess.run(
        [sys.executable, "..\\scripts\\seed_demo_data.py"],
        cwd=BACKEND,
        env=env,
        capture_output=True,
        text=True,
    )
    assert first_seed.returncode == 0, first_seed.stderr

    repeat_env = {
        key: value
        for key, value in env.items()
        if key not in {"DEMO_ADMIN_PASSWORD", "DEMO_AGENT_PASSWORD"}
    }
    second_seed = subprocess.run(
        [sys.executable, "..\\scripts\\seed_demo_data.py"],
        cwd=BACKEND,
        env=repeat_env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=5,
    )
    assert second_seed.returncode == 0, second_seed.stderr

    engine = create_engine(database_url)
    with sessionmaker(bind=engine)() as session:
        assert session.scalar(select(func.count()).select_from(User)) == 2
        assert session.scalar(select(func.count()).select_from(Ticket)) == 20


def test_seed_does_not_read_passwords_when_both_demo_users_already_exist(monkeypatch, tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'seed-unit.db'}")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    with factory() as session:
        session.add_all(
            [
                User(username="demo-admin", password_hash="hash", role="admin"),
                User(username="demo-agent", password_hash="hash", role="agent"),
            ]
        )
        session.commit()

    seed = _load_seed_module()
    monkeypatch.setattr(seed, "SessionLocal", factory)
    monkeypatch.delenv("DEMO_ADMIN_PASSWORD", raising=False)
    monkeypatch.delenv("DEMO_AGENT_PASSWORD", raising=False)
    prompts: list[str] = []

    def no_prompt(prompt: str) -> str:
        prompts.append(prompt)
        raise AssertionError("an idempotent rerun must not request a password")

    monkeypatch.setattr(seed, "getpass", no_prompt)
    seed.main()

    assert prompts == []
