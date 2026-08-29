from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.features.auth.models import User
from app.features.tickets.repository import get_task, get_task_logs
from app.features.tickets.schemas import ModelCallLogResponse, TaskResponse

router = APIRouter(prefix="/tasks", tags=["tasks"])
SAFE_TASK_ERROR_MESSAGE = "Classification failed. Please retry."


@router.get("/{task_id}", response_model=TaskResponse, response_model_exclude_none=True)
def read_task(
    task_id: int,
    session: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
) -> TaskResponse:
    task = get_task(session, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    include_raw_output = user.role == "admin"
    logs = [
        ModelCallLogResponse(
            model=log.model,
            latency_ms=log.latency_ms,
            escalated=log.escalated,
            escalation_reason=log.escalation_reason,
            validation_status=log.validation_status,
            failure_reason=log.failure_reason,
            raw_output=log.raw_output if include_raw_output else None,
            raw_output_truncated=log.raw_output_truncated if include_raw_output else None,
            raw_output_original_length=(
                log.raw_output_original_length if include_raw_output else None
            ),
        )
        for log in get_task_logs(session, task.id)
    ]
    return TaskResponse(
        id=task.id,
        ticket_id=task.ticket_id,
        task_type=task.task_type,
        status=task.status,
        error_message=(
            task.error_message
            if user.role == "admin" or task.error_message is None
            else SAFE_TASK_ERROR_MESSAGE
        ),
        created_at=task.created_at,
        started_at=task.started_at,
        finished_at=task.finished_at,
        model_calls=logs,
    )
