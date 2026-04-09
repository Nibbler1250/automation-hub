"""Source model for information sources (GitHub, Gmail, X, Telegram, RSS, etc.)."""

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Table,
    Text,
    text,
)

from app.db.database import metadata

sources = Table(
    "sources",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("organization_id", Integer, ForeignKey("organizations.id"), nullable=True),
    Column("project_id", Integer, ForeignKey("projects.id"), nullable=True),
    Column("name", String(200), nullable=False),
    Column("source_type", String(30), nullable=False),
    Column("config", Text, nullable=False, server_default=text("'{}'")),  # JSON
    Column("ai_config", Text, nullable=True),  # JSON
    Column("is_active", Boolean, nullable=False, server_default=text("1")),
    Column("poll_schedule", String(100), nullable=True),  # cron expression
    Column("last_polled_at", DateTime(timezone=True), nullable=True),
    Column("last_error", Text, nullable=True),
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    ),
    Column("updated_at", DateTime(timezone=True), nullable=True),
)
