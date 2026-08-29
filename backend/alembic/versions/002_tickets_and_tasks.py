"""add tickets, AI tasks, model logs, and corrections

Revision ID: 002_tickets_and_tasks
Revises: 20260811_02
Create Date: 2026-08-12
"""

import sqlalchemy as sa
from alembic import op

revision = "002_tickets_and_tasks"
down_revision = "20260811_02"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "tickets",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("channel", sa.String(length=50), nullable=False),
        sa.Column("created_by_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("category", sa.String(length=50)),
        sa.Column("department", sa.String(length=50)),
        sa.Column("priority", sa.String(length=20)),
        sa.Column("confidence", sa.Float()),
        sa.Column("reason", sa.String(length=500)),
        sa.Column("needs_review", sa.Boolean()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_table(
        "ai_tasks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("ticket_id", sa.Integer(), sa.ForeignKey("tickets.id"), nullable=False),
        sa.Column("task_type", sa.String(length=50), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("error_message", sa.String(length=500)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_ai_tasks_ticket_id", "ai_tasks", ["ticket_id"])
    op.create_index("ix_ai_tasks_status", "ai_tasks", ["status"])
    op.create_table(
        "ai_model_call_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("task_id", sa.Integer(), sa.ForeignKey("ai_tasks.id"), nullable=False),
        sa.Column("model", sa.String(length=100), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=False),
        sa.Column("escalated", sa.Boolean(), nullable=False),
        sa.Column("escalation_reason", sa.String(length=100)),
        sa.Column("raw_output", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_ai_model_call_logs_task_id", "ai_model_call_logs", ["task_id"])
    op.create_table(
        "ai_corrections",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("ticket_id", sa.Integer(), sa.ForeignKey("tickets.id"), nullable=False),
        sa.Column("field_name", sa.String(length=50), nullable=False),
        sa.Column("old_value", sa.JSON()),
        sa.Column("new_value", sa.JSON()),
        sa.Column("corrected_by_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("corrected_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_ai_corrections_ticket_id", "ai_corrections", ["ticket_id"])


def downgrade() -> None:
    op.drop_index("ix_ai_corrections_ticket_id", table_name="ai_corrections")
    op.drop_table("ai_corrections")
    op.drop_index("ix_ai_model_call_logs_task_id", table_name="ai_model_call_logs")
    op.drop_table("ai_model_call_logs")
    op.drop_index("ix_ai_tasks_status", table_name="ai_tasks")
    op.drop_index("ix_ai_tasks_ticket_id", table_name="ai_tasks")
    op.drop_table("ai_tasks")
    op.drop_table("tickets")
