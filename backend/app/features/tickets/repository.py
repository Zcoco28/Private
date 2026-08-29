from collections.abc import Iterable

from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.features.tasks.models import AITask, AIModelCallLog
from app.features.tickets.models import AICorrection, Ticket


def create_ticket(session: Session, ticket: Ticket) -> Ticket:
    session.add(ticket)
    session.commit()
    session.refresh(ticket)
    return ticket


def get_ticket(session: Session, ticket_id: int) -> Ticket | None:
    return session.get(Ticket, ticket_id)


def list_tickets(session: Session, page: int, page_size: int) -> tuple[list[Ticket], int]:
    statement = select(Ticket).order_by(Ticket.created_at.desc(), Ticket.id.desc())
    tickets = list(session.scalars(statement.offset((page - 1) * page_size).limit(page_size)))
    total = session.scalar(select(func.count()).select_from(Ticket)) or 0
    return tickets, total


@dataclass(frozen=True)
class ClassificationTaskQueueResult:
    task: AITask
    created: bool


def get_active_classification_task(session: Session, ticket_id: int) -> AITask | None:
    return session.scalar(
        select(AITask)
        .where(
            AITask.ticket_id == ticket_id,
            AITask.task_type == "ticket_classification",
            AITask.status.in_(("pending", "running")),
        )
        .order_by(AITask.id)
    )


def get_or_create_classification_task(
    session: Session, ticket_id: int, *, stale_before: datetime | None = None
) -> ClassificationTaskQueueResult:
    existing = get_active_classification_task(session, ticket_id)
    if existing is not None:
        if (
            existing.status == "running"
            and stale_before is not None
            and existing.updated_at.replace(tzinfo=None) < stale_before.replace(tzinfo=None)
        ):
            observed_lease = existing.lease_generation
            observed_updated_at = existing.updated_at
            recovered = recover_stale_classification_task(
                session,
                existing.id,
                observed_lease=observed_lease,
                observed_updated_at=observed_updated_at,
            )
            session.expire_all()
            current = get_active_classification_task(session, ticket_id)
            if current is not None:
                return ClassificationTaskQueueResult(task=current, created=False)
            if recovered:
                raise RuntimeError("recovered task disappeared")
            existing = None
        if existing is not None:
            return ClassificationTaskQueueResult(task=existing, created=False)
    task = AITask(ticket_id=ticket_id, status="pending")
    session.add(task)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        existing = get_active_classification_task(session, ticket_id)
        if existing is None:
            raise
        return ClassificationTaskQueueResult(task=existing, created=False)
    session.refresh(task)
    return ClassificationTaskQueueResult(task=task, created=True)


def get_task(session: Session, task_id: int) -> AITask | None:
    return session.get(AITask, task_id)


def recover_stale_classification_task(
    session: Session,
    task_id: int,
    *,
    observed_lease: int,
    observed_updated_at: datetime,
) -> bool:
    recovered_at = datetime.now(observed_updated_at.tzinfo or timezone.utc)
    result = session.execute(
        update(AITask)
        .where(
            AITask.id == task_id,
            AITask.status == "running",
            AITask.lease_generation == observed_lease,
            AITask.updated_at == observed_updated_at,
        )
        .values(
            status="pending",
            lease_generation=AITask.lease_generation + 1,
            updated_at=recovered_at,
            started_at=None,
            finished_at=None,
            error_message=None,
        )
    )
    session.commit()
    return result.rowcount == 1


def claim_pending_task(session: Session, task_id: int, started_at: datetime) -> int | None:
    lease_generation = session.scalar(
        update(AITask)
        .where(AITask.id == task_id, AITask.status == "pending")
        .values(
            status="running",
            lease_generation=AITask.lease_generation + 1,
            updated_at=started_at,
            started_at=started_at,
            finished_at=None,
            error_message=None,
        )
        .returning(AITask.lease_generation)
    )
    session.commit()
    return lease_generation


def get_task_logs(session: Session, task_id: int) -> list[AIModelCallLog]:
    return list(
        session.scalars(
            select(AIModelCallLog).where(AIModelCallLog.task_id == task_id).order_by(AIModelCallLog.id)
        )
    )


def add_corrections(session: Session, corrections: Iterable[AICorrection]) -> None:
    session.add_all(corrections)
