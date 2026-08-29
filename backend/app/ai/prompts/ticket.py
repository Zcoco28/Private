from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class TicketClassificationOutput(BaseModel):
    """The persistable classification contract returned by ticket models."""

    model_config = ConfigDict(extra="forbid")

    category: Literal[
        "refund",
        "logistics",
        "account",
        "technical",
        "complaint",
        "product_consultation",
        "order_query",
        "other",
    ]
    department: Literal[
        "after_sales",
        "logistics",
        "account_support",
        "technical_support",
        "customer_service",
    ]
    priority: Literal["low", "medium", "high", "urgent"]
    confidence: float = Field(ge=0, le=1)
    reason: str = Field(min_length=1, max_length=500)
    needs_review: bool


def build_ticket_classification_prompt(text: str) -> str:
    return f"""You classify a customer-service ticket. Return only one JSON object, with no markdown.
Allowed category values: refund, logistics, account, technical, complaint, product_consultation, order_query, other.
Allowed department values: after_sales, logistics, account_support, technical_support, customer_service.
Allowed priority values: low, medium, high, urgent.
Required fields: category, department, priority, confidence (0 to 1), reason, needs_review.
Ticket text:
{text}
"""
