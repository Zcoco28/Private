from app.ai.router import ComplexityRouter
from app.ai.types import AIRequest


def request_factory(text: str, **metadata: object) -> AIRequest:
    return AIRequest(task_type="ticket_classification", text=text, metadata=metadata)


def test_short_single_issue_uses_fast_model():
    router = ComplexityRouter()

    assert router.choose(request_factory("我要退款")) == "qwen2:0.5b"


def test_multiple_questions_use_main_model():
    router = ComplexityRouter()

    assert router.choose(request_factory("退款多久到账？运费谁承担？")) == "qwen2.5:7b"


def test_complaint_escalation_keyword_uses_main_model():
    router = ComplexityRouter()

    assert router.choose(request_factory("我要向消费者协会投诉你们的虚假宣传")) == "qwen2.5:7b"


def test_force_main_metadata_uses_main_model():
    router = ComplexityRouter()

    assert router.choose(request_factory("我要退款", force_main=True)) == "qwen2.5:7b"


def test_long_text_uses_main_model():
    router = ComplexityRouter(max_fast_text_length=12)

    assert router.choose(request_factory("这是一段超过快速模型处理阈值的文本")) == "qwen2.5:7b"
