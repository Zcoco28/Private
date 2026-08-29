from typing import Final
from threading import BoundedSemaphore

import httpx

from app.ai.types import ModelGateway
from app.core.config import Settings


DEFAULT_NUM_PREDICT: Final = 256
DEFAULT_TIMEOUT_SECONDS: Final = 10.0


class ModelGatewayError(RuntimeError):
    """A model gateway request could not produce a usable response."""


class ModelGatewayTimeout(ModelGatewayError):
    """The local Ollama endpoint did not answer within the configured timeout."""


class OllamaClient:
    """Small synchronous Ollama gateway for bounded classification calls."""

    def __init__(
        self,
        base_url: str,
        *,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
        num_predict: int = DEFAULT_NUM_PREDICT,
        max_concurrency: int = 1,
        client: httpx.Client | None = None,
    ) -> None:
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        if num_predict <= 0:
            raise ValueError("num_predict must be positive")
        if max_concurrency <= 0:
            raise ValueError("max_concurrency must be positive")
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.num_predict = num_predict
        # Ollama is a local service. Ignore shell/system proxy variables so
        # localhost requests cannot be redirected to an HTTP proxy.
        self._client = client or httpx.Client(trust_env=False)
        self._generation_slots = BoundedSemaphore(max_concurrency)

    @classmethod
    def from_settings(
        cls, settings: Settings, *, client: httpx.Client | None = None
    ) -> "OllamaClient":
        return cls(
            base_url=settings.ollama_base_url,
            timeout_seconds=settings.ollama_timeout_seconds,
            num_predict=settings.ollama_num_predict,
            max_concurrency=settings.ollama_max_concurrency,
            client=client,
        )

    def generate(self, model: str, prompt: str) -> str:
        payload = {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0, "num_predict": self.num_predict},
        }
        with self._generation_slots:
            try:
                response = self._client.post(
                    f"{self.base_url}/api/generate",
                    json=payload,
                    timeout=self.timeout_seconds,
                )
                response.raise_for_status()
            except httpx.TimeoutException as exc:
                raise ModelGatewayTimeout("Ollama generation timed out") from exc
            except httpx.HTTPError as exc:
                raise ModelGatewayError("Ollama generation request failed") from exc

        try:
            body = response.json()
        except ValueError as exc:
            raise ModelGatewayError("Ollama returned a non-JSON response") from exc

        generated = body.get("response") if isinstance(body, dict) else None
        if not isinstance(generated, str):
            raise ModelGatewayError("Ollama response did not contain generated text")
        return generated

    def close(self) -> None:
        self._client.close()


__all__ = [
    "ModelGateway",
    "ModelGatewayError",
    "ModelGatewayTimeout",
    "OllamaClient",
]
