from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.ai.engine import AIEngine
from app.ai.ollama_client import OllamaClient
from app.api.router import router
from app.core.config import get_settings


def create_app() -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        gateway = OllamaClient.from_settings(get_settings())
        app.state.ai_engine = AIEngine(gateway)
        try:
            yield
        finally:
            gateway.close()

    app = FastAPI(lifespan=lifespan)
    app.include_router(router, prefix="/api/v1")
    return app


app = create_app()
