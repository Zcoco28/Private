import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import update
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.ai.engine import AIEngine, AIProcessingError
from app.ai.prompts.ticket import TicketClassificationOutput
from app.ai.types import AIRequest
from app.core.config import get_settings
from app.features.tasks.models import AITask, AIModelCallLog
from app.features.tickets.models import AICorrection, Ticket
from app.features.tickets.repository import (
    add_corrections,
    create_ticket,
    claim_pending_task,
    get_or_create_classification_task,
    get_ticket,
    list_tickets as read_ticket_page,
)
from app.features.tickets.schemas import TicketCreate

MAX_TASK_ERROR_LENGTH = 500
CLASSIFICATION_FIELDS = (
    "category",
    "department",
    "priority",
    "confidence",
    "reason",
    "needs_review",
)
logger = logging.getLogger(__name__)


def create_new_ticket(session: Session, payload: TicketCreate, user_id: int) -> Ticket:
    return create_ticket(
        session,
        Ticket(
            title=payload.title,
            description=payload.description,
            channel=payload.channel,
            created_by_user_id=user_id,
        ),
    )


def list_ticket_page(session: Session, page: int, page_size: int) -> tuple[list[Ticket], int]:
    return read_ticket_page(session, page, page_size)


def queue_classification(session: Session, ticket_id: int):
    if get_ticket(session, ticket_id) is None:
        return None
    # This commit completes the durable input before a background worker can start.
    stale_before = datetime.now(timezone.utc) - timedelta(
        seconds=get_settings().ai_task_stale_after_seconds
    )
    return get_or_create_classification_task(session, ticket_id, stale_before=stale_before)


def _persist_attempt_logs(session: Session, task_id: int, attempts) -> None:
    session.add_all(
        [
            AIModelCallLog(
                task_id=task_id,
                model=attempt.model,
                latency_ms=attempt.latency_ms,
                escalated=attempt.escalated,
                escalation_reason=attempt.escalation_reason,
                validation_status=attempt.validation_status,
                failure_reason=attempt.failure_reason,
                raw_output=attempt.raw_output,
                raw_output_truncated=attempt.raw_output_truncated,
                raw_output_original_length=attempt.raw_output_original_length,
            )
            for attempt in attempts
        ]
    )


def _finalize_task_if_current(
    session: Session,
    *,
    task_id: int,
    lease_generation: int,
    status: str,
    error_message: str | None,
    attempts,
    ticket_id: int | None = None,
    classification_version: int | None = None,
    classification: TicketClassificationOutput | None = None,
) -> bool:
    finished_at = datetime.now(timezone.utc)
    result = session.execute(
        update(AITask)
        .where(
            AITask.id == task_id,
            AITask.status == "running",
            AITask.lease_generation == lease_generation,
        )
        .values(
            status=status,
            error_message=error_message,
            finished_at=finished_at,
            updated_at=finished_at,
        )
    )
    if result.rowcount != 1:
        session.rollback()
        logger.warning(
            "Discarding obsolete AI task lease result",
            extra={
                "task_id": task_id,
                "lease_generation": lease_generation,
                "attempt_count": len(attempts),
            },
        )
        return False

    if classification is not None:
        values = {field: getattr(classification, field) for field in CLASSIFICATION_FIELDS}
        session.execute(
            update(Ticket)
            .where(
                Ticket.id == ticket_id,
                Ticket.classification_version == classification_version,
            )
            .values(**values)
        )
    _persist_attempt_logs(session, task_id, attempts)
    session.commit()
    return True


def process_ticket_classification(task_id: int, bind: Engine, ai_engine: AIEngine) -> None:
    """Run in a new session so request cleanup cannot invalidate background work."""
    factory = sessionmaker(bind=bind, autoflush=False, autocommit=False)
    with factory() as session:
        lease_generation = claim_pending_task(session, task_id, datetime.now(timezone.utc))
        if lease_generation is None:
            return
        task = session.get(AITask, task_id)
        ticket_id = task.ticket_id

        try:
            ticket = session.get(Ticket, ticket_id)
            if ticket is None:
                raise LookupError("ticket not found")
            ticket_id = ticket.id
            classification_version = ticket.classification_version
            title, description, channel = ticket.title, ticket.description, ticket.channel
            session.commit()
            result = ai_engine.run(
                AIRequest(
                    task_type="ticket_classification",
                    text=f"{title}\n{description}",
                    metadata={"ticket_id": ticket_id, "channel": channel},
                ),
                TicketClassificationOutput,
            )
            output = TicketClassificationOutput.model_validate(result.data)
            _finalize_task_if_current(
                session,
                task_id=task_id,
                lease_generation=lease_generation,
                status="completed",
                error_message=None,
                attempts=result.attempts,
                ticket_id=ticket_id,
                classification_version=classification_version,
                classification=output,
            )
        except AIProcessingError as exc:
            _finalize_task_if_current(
                session,
                task_id=task_id,
                lease_generation=lease_generation,
                status="failed",
                error_message=exc.to_persistence_message(MAX_TASK_ERROR_LENGTH),
                attempts=exc.attempts,
            )
        except Exception as exc:
            session.rollback()
            logger.exception("Unexpected ticket classification failure", extra={"task_id": task_id})
            _finalize_task_if_current(
                session,
                task_id=task_id,
                lease_generation=lease_generation,
                status="failed",
                error_message=str(exc)[:MAX_TASK_ERROR_LENGTH],
                attempts=[],
            )


def apply_classification_correction(
    session: Session,
    ticket: Ticket,
    replacement: TicketClassificationOutput,
    user_id: int,
) -> Ticket:
    corrections: list[AICorrection] = []
    for field in CLASSIFICATION_FIELDS:
        old_value = getattr(ticket, field)
        new_value = getattr(replacement, field)
        if old_value != new_value:
            corrections.append(
                AICorrection(
                    ticket_id=ticket.id,
                    field_name=field,
                    old_value=old_value,
                    new_value=new_value,
                    corrected_by_user_id=user_id,
                )
            )
            setattr(ticket, field, new_value)
    add_corrections(session, corrections)
    ticket.classification_version += 1
    session.commit()
    session.refresh(ticket)
    return ticket
