from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.ai.engine import AIEngine
from app.core.database import get_db
from app.core.security import get_current_user
from app.features.auth.models import User
from app.features.tickets.repository import get_ticket
from app.features.tickets.schemas import (
    ClassificationTaskResponse,
    TicketClassificationOutput,
    TicketCreate,
    TicketResponse,
    TicketPageResponse,
)
from app.features.tickets.service import (
    apply_classification_correction,
    create_new_ticket,
    list_ticket_page,
    process_ticket_classification,
    queue_classification,
)

router = APIRouter(prefix="/tickets", tags=["tickets"])


def get_ai_engine(request: Request) -> AIEngine:
    return request.app.state.ai_engine


@router.post("", response_model=TicketResponse, status_code=status.HTTP_201_CREATED)
def create_ticket_endpoint(
    payload: TicketCreate,
    session: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
) -> TicketResponse:
    return create_new_ticket(session, payload, user.id)


@router.get("", response_model=TicketPageResponse)
def read_tickets(
    session: Annotated[Session, Depends(get_db)],
    _: Annotated[User, Depends(get_current_user)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> TicketPageResponse:
    tickets, total = list_ticket_page(session, page, page_size)
    return TicketPageResponse(items=tickets, total=total, page=page, page_size=page_size)


@router.get("/{ticket_id}", response_model=TicketResponse)
def read_ticket(
    ticket_id: int,
    session: Annotated[Session, Depends(get_db)],
    _: Annotated[User, Depends(get_current_user)],
) -> TicketResponse:
    ticket = get_ticket(session, ticket_id)
    if ticket is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")
    return ticket


@router.post("/{ticket_id}/classify", response_model=ClassificationTaskResponse)
def classify_ticket(
    ticket_id: int,
    background_tasks: BackgroundTasks,
    session: Annotated[Session, Depends(get_db)],
    _: Annotated[User, Depends(get_current_user)],
    ai_engine: Annotated[AIEngine, Depends(get_ai_engine)],
) -> ClassificationTaskResponse:
    task = queue_classification(session, ticket_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")
    if task.task.status == "pending":
        # Session.get_bind() lets tests and production workers use the same committed database.
        background_tasks.add_task(process_ticket_classification, task.task.id, session.get_bind(), ai_engine)
    return ClassificationTaskResponse(task_id=task.task.id, status=task.task.status)


@router.patch("/{ticket_id}/classification", response_model=TicketResponse)
def correct_classification(
    ticket_id: int,
    payload: TicketClassificationOutput,
    session: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
) -> TicketResponse:
    ticket = get_ticket(session, ticket_id)
    if ticket is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")
    return apply_classification_correction(session, ticket, payload, user.id)
