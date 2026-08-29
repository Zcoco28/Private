from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "sqlite:///./customer_service.db"
    ollama_base_url: str = "http://localhost:11434"
    ollama_fast_model: str = "qwen2:0.5b"
    ollama_main_model: str = "qwen2.5:7b"
    ollama_timeout_seconds: float = 10.0
    ollama_num_predict: int = 256
    ollama_max_concurrency: int = 1
    ai_task_stale_after_seconds: int = Field(default=900, gt=0)
    jwt_secret: str | None = None

    # Keep local configuration anchored to the backend package, independent of
    # whether Alembic, Uvicorn, or a helper script is started from another cwd.
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env", extra="ignore"
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
