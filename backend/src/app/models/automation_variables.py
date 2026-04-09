"""Automation variables — key-value pairs per automation (Railway-style)."""

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Table,
    Text,
    UniqueConstraint,
    text,
)

from app.db.database import metadata

automation_variables = Table(
    "automation_variables",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("automation_id", Integer, ForeignKey("auto_automations.id"), nullable=True),
    Column("organization_id", Integer, ForeignKey("organizations.id"), nullable=True),
    Column("key", String(100), nullable=False),
    Column("value", Text, nullable=False, server_default=text("''")),
    Column("is_secret", Boolean, nullable=False, server_default=text("0")),
    Column("description", Text, nullable=True),
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    ),
    Column("updated_at", DateTime(timezone=True), nullable=True),
    UniqueConstraint("automation_id", "key", name="uq_automation_variables_automation_key"),
)
