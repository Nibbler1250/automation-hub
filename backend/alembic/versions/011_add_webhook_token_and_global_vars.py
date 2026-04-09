"""Add webhook_token to auto_automations and make automation_variables.automation_id nullable for global vars.

Revision ID: 011
Revises: 010
Create Date: 2026-03-16
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "011"
down_revision: Union[str, None] = "010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _column_exists(table_name: str, column_name: str) -> bool:
    conn = op.get_bind()
    result = conn.execute(sa.text(f"PRAGMA table_info({table_name})"))
    return any(row[1] == column_name for row in result)


def upgrade() -> None:
    # Add webhook_token column to auto_automations
    if not _column_exists("auto_automations", "webhook_token"):
        op.add_column(
            "auto_automations",
            sa.Column(
                "webhook_token",
                sa.String(64),
                nullable=True,
                unique=True,
            ),
        )

    # Make automation_id nullable for global variables
    # SQLite doesn't support ALTER COLUMN, so we use batch mode
    with op.batch_alter_table("automation_variables") as batch_op:
        batch_op.alter_column(
            "automation_id",
            existing_type=sa.Integer,
            nullable=True,
        )


def downgrade() -> None:
    op.drop_column("auto_automations", "webhook_token")

    with op.batch_alter_table("automation_variables") as batch_op:
        batch_op.alter_column(
            "automation_id",
            existing_type=sa.Integer,
            nullable=False,
        )
