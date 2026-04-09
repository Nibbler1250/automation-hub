"""Execution history model for tracking cron/service job runs."""

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Table, Text, text

from app.db.database import metadata

execution_history = Table(
    "execution_history",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("organization_id", Integer, ForeignKey("organizations.id"), nullable=True),
    Column("job_id", Integer, ForeignKey("jobs.id"), nullable=False),
    Column("started_at", DateTime(timezone=True), nullable=False),
    Column("finished_at", DateTime(timezone=True), nullable=True),
    Column("exit_code", Integer, nullable=True),
    Column("status", String(20), nullable=False),  # running, success, failed, timeout
    Column("output", Text, nullable=True),
    Column("duration_seconds", Float, nullable=True),
    Column("triggered_by", String(20), nullable=False, server_default=text("'schedule'")),
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    ),
)
