"""Job model for cron jobs and systemd services/timers."""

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

jobs = Table(
    "jobs",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("organization_id", Integer, ForeignKey("organizations.id"), nullable=True),
    Column("project_id", Integer, ForeignKey("projects.id"), nullable=True),
    Column("machine_id", Integer, ForeignKey("machines.id"), nullable=False),
    Column("name", String(200), nullable=False),
    Column("job_type", String(30), nullable=False),  # crontab, systemd_timer, systemd_service
    Column("schedule", Text, nullable=True),
    Column("command", Text, nullable=True),
    Column("description", Text, nullable=True),
    Column("status", String(20), nullable=False, server_default=text("'unknown'")),
    Column("is_managed", Boolean, nullable=False, server_default=text("0")),
    Column("healthcheck_uuid", String(36), nullable=True),
    Column("last_run_at", DateTime(timezone=True), nullable=True),
    Column("next_run_at", DateTime(timezone=True), nullable=True),
    Column("last_exit_code", Integer, nullable=True),
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    ),
    Column("updated_at", DateTime(timezone=True), nullable=True),
    UniqueConstraint("machine_id", "name", "job_type", name="uq_jobs_machine_name_type"),
)
