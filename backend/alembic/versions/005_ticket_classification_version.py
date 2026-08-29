"""add ticket classification version

Revision ID: 005_ticket_classification_version
Revises: 004_explicit_raw_output_truncation
Create Date: 2026-08-12
"""

import sqlalchemy as sa
from alembic import op

revision = "005_ticket_classification_version"
down_revision = "004_explicit_raw_output_truncation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("tickets") as batch_op:
        batch_op.add_column(
            sa.Column("classification_version", sa.Integer(), nullable=False, server_default="0")
        )


def downgrade() -> None:
    with op.batch_alter_table("tickets") as batch_op:
        batch_op.drop_column("classification_version")
