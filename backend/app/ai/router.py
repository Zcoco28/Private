from app.ai.types import AIRequest
from app.core.config import Settings, get_settings


class ComplexityRouter:
    """Route deterministic, low-risk requests to the fast local model."""

    COMPLAINT_ESCALATION_TERMS = (
        "投诉",
        "举报",
        "起诉",
        "维权",
        "消协",
        "12315",
        "欺诈",
        "诈骗",
        "compensation",
        "lawsuit",
        "complaint",
    )

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        fast_model: str | None = None,
        main_model: str | None = None,
        max_fast_text_length: int = 280,
    ) -> None:
        if max_fast_text_length < 1:
            raise ValueError("max_fast_text_length must be positive")
        configured = settings or get_settings()
        self.fast_model = fast_model or configured.ollama_fast_model
        self.main_model = main_model or configured.ollama_main_model
        self.max_fast_text_length = max_fast_text_length

    def choose(self, request: AIRequest) -> str:
        text = request.text.strip()
        normalized = text.casefold()
        if request.metadata.get("force_main") is True:
            return self.main_model
        if len(text) > self.max_fast_text_length:
            return self.main_model
        if text.count("?") + text.count("？") >= 2:
            return self.main_model
        if any(term in normalized for term in self.COMPLAINT_ESCALATION_TERMS):
            return self.main_model
        return self.fast_model
