"""Create repeatable local demonstration accounts and tickets.

Passwords are received through non-echoing getpass prompts or process environment
variables, hashed by the existing auth service, and never printed or persisted in source.
"""

from __future__ import annotations

import os
import sys
from getpass import getpass
from pathlib import Path

from sqlalchemy import select

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.database import SessionLocal  # noqa: E402
from app.features.auth.service import create_user, get_user_by_username  # noqa: E402
from app.features.tickets.models import Ticket  # noqa: E402
from app.features.tickets.schemas import TicketCreate  # noqa: E402
from app.features.tickets.service import create_new_ticket  # noqa: E402

DEMO_TICKETS = [
    ("Refund status", "I have not received the refund for order R-100.", "web"),
    ("Return label", "Please send a return label for an unsuitable item.", "email"),
    ("Package delayed", "My parcel has not moved for five days.", "web"),
    ("Wrong delivery address", "Can the delivery address be corrected?", "phone"),
    ("Cannot sign in", "The account sign-in code does not arrive.", "web"),
    ("Change phone", "I need to replace the phone number on my account.", "email"),
    ("Checkout error", "Checkout displays an unexpected error.", "web"),
    ("App crash", "The mobile app crashes when I open orders.", "phone"),
    ("Service complaint", "The support response was dismissive.", "email"),
    ("Repeated charge", "I was charged twice for one purchase.", "web"),
    ("Refund timeline", "When will my card refund arrive?", "phone"),
    ("Tracking number", "The tracking number has no carrier updates.", "web"),
    ("Password reset", "Please help me reset a locked account.", "email"),
    ("Browser issue", "The order page does not load in my browser.", "web"),
    ("Product question", "Does this product work with the previous version?", "phone"),
    ("Order enquiry", "Can I amend the quantity before shipment?", "web"),
    ("Missing parcel", "The courier marked delivery but nothing arrived.", "email"),
    ("Cancel order", "I want to cancel an order placed today.", "web"),
    ("Subscription charge", "Please explain this subscription charge.", "phone"),
    ("Escalated complaint", "I need a manager to review this service complaint.", "email"),
]


def required_password(name: str) -> str:
    password = os.environ.get(name)
    if password:
        return password
    return getpass(f"{name} (input is not echoed): ")


def main() -> None:
    with SessionLocal() as session:
        admin = get_user_by_username(session, "demo-admin")
        if admin is None:
            admin = create_user(
                session,
                username="demo-admin",
                password=required_password("DEMO_ADMIN_PASSWORD"),
                role="admin",
            )
        agent = get_user_by_username(session, "demo-agent")
        if agent is None:
            agent = create_user(
                session,
                username="demo-agent",
                password=required_password("DEMO_AGENT_PASSWORD"),
                role="agent",
            )

        existing_titles = set(session.scalars(select(Ticket.title).where(Ticket.title.like("[DEMO] %"))))
        for title, description, channel in DEMO_TICKETS:
            demo_title = f"[DEMO] {title}"
            if demo_title not in existing_titles:
                create_new_ticket(
                    session,
                    TicketCreate(title=demo_title, description=description, channel=channel),
                    agent.id,
                )
        print("Demo data is ready: 2 accounts and 20 category-diverse tickets.")


if __name__ == "__main__":
    main()
