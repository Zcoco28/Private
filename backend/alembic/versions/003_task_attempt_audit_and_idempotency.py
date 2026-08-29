"""add attempt audit fields and active ticket task uniqueness

Revision ID: 003_task_attempt_audit_and_idempotency
Revises: 002_tickets_and_tasks
Create Date: 2026-08-12
"""

import sqlalchemy as sa
from alembic import op

revision = "003_task_attempt_audit_and_idempotency"
down_revision = "002_tickets_and_tasks"
branch_labels = None
depends_on = None

_ACTIVE_TASK_PREDICATE = "status IN ('pending', 'running')"


def upgrade() -> None:
    with op.batch_alter_table("ai_model_call_logs") as batch_op:
        batch_op.add_column(sa.Column("validation_status", sa.String(length=32), nullable=True))
        batch_op.add_column(sa.Column("failure_reason", sa.String(length=100), nullable=True))
        batch_op.alter_column("raw_output", existing_type=sa.Text(), nullable=True)
    op.execute("UPDATE ai_model_call_logs SET validation_status = 'succeeded'")
    with op.batch_alter_table("ai_model_call_logs") as batch_op:
        batch_op.alter_column("validation_status", existing_type=sa.String(length=32), nullable=False)
    op.create_index(
        "uq_ai_tasks_active_ticket",
        "ai_tasks",
        ["ticket_id", "task_type"],
        unique=True,
        sqlite_where=sa.text(_ACTIVE_TASK_PREDICATE),
        postgresql_where=sa.text(_ACTIVE_TASK_PREDICATE),
    )


def downgrade() -> None:
    op.drop_index("uq_ai_tasks_active_ticket", table_name="ai_tasks")
    op.execute("UPDATE ai_model_call_logs SET raw_output = '' WHERE raw_output IS NULL")
    with op.batch_alter_table("ai_model_call_logs") as batch_op:
        batch_op.alter_column("raw_output", existing_type=sa.Text(), nullable=False)
        batch_op.drop_column("failure_reason")
        batch_op.drop_column("validation_status")
