"""Modèle templates d'automations pré-configurés."""

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Integer,
    String,
    Table,
    Text,
    text,
)

from app.db.database import metadata

automation_templates = Table(
    "automation_templates",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("name", String(200), nullable=False),
    Column("description", Text, nullable=True),
    Column("category", String(50), nullable=False),
    Column("icon", String(50), nullable=True),
    Column("automation_type", String(30), nullable=False),
    Column("default_config", Text, nullable=False, server_default=text("'{}'")),
    Column("default_ai_config", Text, nullable=True),
    Column("default_action_config", Text, nullable=False, server_default=text("'{}'")),
    Column("default_schedule", String(100), nullable=True),
    Column("required_services", Text, nullable=True),
    Column("difficulty", String(20), nullable=False, server_default=text("'easy'")),
    Column("is_builtin", Boolean, nullable=False, server_default=text("1")),
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    ),
)
