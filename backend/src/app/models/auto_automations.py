"""Automation model for scheduled actions (email checks, AI analysis, etc.)."""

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

auto_automations = Table(
    "auto_automations",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("organization_id", Integer, ForeignKey("organizations.id"), nullable=True),
    Column("project_id", Integer, ForeignKey("projects.id"), nullable=True),
    Column("name", String(200), nullable=False),
    Column("automation_type", String(30), nullable=False),  # email_check, email_parse, feed_digest, condition_action, custom
    Column("is_active", Boolean, nullable=False, server_default=text("1")),
    Column("schedule", String(100), nullable=True),  # cron expression
    Column("config", Text, nullable=False, server_default=text("'{}'")),  # JSON
    Column("ai_config", Text, nullable=True),  # JSON
    Column("action_config", Text, nullable=False, server_default=text("'{}'")),  # JSON
    Column("last_run_at", DateTime(timezone=True), nullable=True),
    Column("last_result", Text, nullable=True),  # JSON
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    ),
    Column("updated_at", DateTime(timezone=True), nullable=True),
    Column("webhook_token", String(64), nullable=True, unique=True),
)

automation_results = Table(
    "automation_results",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("organization_id", Integer, ForeignKey("organizations.id"), nullable=True),
    Column("automation_id", Integer, ForeignKey("auto_automations.id"), nullable=False),
    Column("started_at", DateTime(timezone=True), nullable=False),
    Column("finished_at", DateTime(timezone=True), nullable=True),
    Column("status", String(20), nullable=False),  # success, failed, skipped
    Column("input_data", Text, nullable=True),  # JSON
    Column("ai_response", Text, nullable=True),  # JSON
    Column("actions_executed", Text, nullable=True),  # JSON
    Column("error", Text, nullable=True),
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    ),
)
