"""add AI task lease generation and update timestamp

Revision ID: 006_ai_task_lease_generation
Revises: 005_ticket_classification_version
Create Date: 2026-08-12
"""

import sqlalchemy as sa
from alembic import op

revision = "006_ai_task_lease_generation"
down_revision = "005_ticket_classification_version"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("ai_tasks") as batch_op:
        batch_op.add_column(
            sa.Column("lease_generation", sa.Integer(), nullable=False, server_default="0")
        )
        batch_op.add_column(
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.func.now(),
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("ai_tasks") as batch_op:
        batch_op.drop_column("updated_at")
        batch_op.drop_column("lease_generation")
