"""Alert rules and history models for monitoring jobs and services."""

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

alert_rules = Table(
    "alert_rules",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("organization_id", Integer, ForeignKey("organizations.id"), nullable=True),
    Column("name", String(200), nullable=False),
    Column("job_id", Integer, ForeignKey("jobs.id"), nullable=True),
    Column("machine_id", Integer, ForeignKey("machines.id"), nullable=True),
    Column("condition", String(30), nullable=False),  # job_failed, service_down, no_run_in_hours, machine_offline
    Column("threshold_value", String(50), nullable=True),
    Column("notify_ntfy", Boolean, nullable=False, server_default=text("1")),
    Column("notify_telegram", Boolean, nullable=False, server_default=text("0")),
    Column("notify_github", Boolean, nullable=False, server_default=text("0")),
    Column("notify_mqtt", Boolean, nullable=False, server_default=text("0")),
    Column("cooldown_minutes", Integer, nullable=False, server_default=text("60")),
    Column("is_active", Boolean, nullable=False, server_default=text("1")),
    Column("last_triggered_at", DateTime(timezone=True), nullable=True),
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    ),
    Column("updated_at", DateTime(timezone=True), nullable=True),
)

alert_history = Table(
    "alert_history",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("organization_id", Integer, ForeignKey("organizations.id"), nullable=True),
    Column("rule_id", Integer, ForeignKey("alert_rules.id"), nullable=True),
    Column("job_id", Integer, ForeignKey("jobs.id"), nullable=True),
    Column("machine_id", Integer, ForeignKey("machines.id"), nullable=True),
    Column("severity", String(20), nullable=False, server_default=text("'warning'")),
    Column("message", Text, nullable=False),
    Column("acknowledged", Boolean, nullable=False, server_default=text("0")),
    Column("acknowledged_at", DateTime(timezone=True), nullable=True),
    Column("acknowledged_by", String(100), nullable=True),
    Column("channels_notified", Text, nullable=True),  # JSON
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    ),
)
