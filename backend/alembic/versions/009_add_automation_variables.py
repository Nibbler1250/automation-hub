"""Ajoute la table automation_variables (key-value par automation, style Railway).

Revision ID: 009
Revises: 008
Create Date: 2026-03-15
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "009"
down_revision: Union[str, None] = "008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "automation_variables",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("automation_id", sa.Integer, sa.ForeignKey("auto_automations.id"), nullable=False),
        sa.Column("organization_id", sa.Integer, sa.ForeignKey("organizations.id"), nullable=True),
        sa.Column("key", sa.String(100), nullable=False),
        sa.Column("value", sa.Text, nullable=False, server_default=sa.text("''")),
        sa.Column("is_secret", sa.Boolean, nullable=False, server_default=sa.text("0")),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("automation_id", "key", name="uq_automation_variables_automation_key"),
    )


def downgrade() -> None:
    op.drop_table("automation_variables")
