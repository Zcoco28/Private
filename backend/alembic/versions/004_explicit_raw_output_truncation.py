"""record explicit raw output truncation metadata

Revision ID: 004_explicit_raw_output_truncation
Revises: 003_task_attempt_audit_and_idempotency
Create Date: 2026-08-12
"""

import sqlalchemy as sa
from alembic import op

revision = "004_explicit_raw_output_truncation"
down_revision = "003_task_attempt_audit_and_idempotency"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("ai_model_call_logs") as batch_op:
        batch_op.add_column(
            sa.Column("raw_output_truncated", sa.Boolean(), nullable=False, server_default=sa.false())
        )
        batch_op.add_column(sa.Column("raw_output_original_length", sa.Integer(), nullable=True))
    op.execute(
        "UPDATE ai_model_call_logs SET raw_output_original_length = length(raw_output) "
        "WHERE raw_output IS NOT NULL"
    )


def downgrade() -> None:
    with op.batch_alter_table("ai_model_call_logs") as batch_op:
        batch_op.drop_column("raw_output_original_length")
        batch_op.drop_column("raw_output_truncated")
