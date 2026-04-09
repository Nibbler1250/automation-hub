"""SQLAlchemy Core tables for automation pipelines."""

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

automation_pipelines = Table(
    "automation_pipelines",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("organization_id", Integer, ForeignKey("organizations.id"), nullable=True),
    Column("name", String(200), nullable=False),
    Column("description", Text, nullable=True),
    Column("is_active", Boolean, nullable=False, server_default=text("1")),
    Column("trigger_type", String(50), nullable=False),  # connector, schedule, webhook, manual
    Column("trigger_config", Text, nullable=False, server_default=text("'{}'")),  # JSON
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    ),
    Column("updated_at", DateTime(timezone=True), nullable=True),
)

pipeline_steps = Table(
    "pipeline_steps",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column(
        "pipeline_id",
        Integer,
        ForeignKey("automation_pipelines.id"),
        nullable=False,
    ),
    Column("step_order", Integer, nullable=False),
    Column(
        "automation_id",
        Integer,
        ForeignKey("auto_automations.id"),
        nullable=False,
    ),
    Column("input_mapping", Text, nullable=True),  # JSON: map previous output to this step's input
    Column("condition", Text, nullable=True),  # JSON: condition to run this step
    Column(
        "on_error",
        String(20),
        nullable=False,
        server_default=text("'stop'"),
    ),  # continue, stop, retry
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    ),
)

pipeline_executions = Table(
    "pipeline_executions",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column(
        "pipeline_id",
        Integer,
        ForeignKey("automation_pipelines.id"),
        nullable=False,
    ),
    Column("started_at", DateTime(timezone=True), nullable=False),
    Column("finished_at", DateTime(timezone=True), nullable=True),
    Column("status", String(20), nullable=False),  # running, success, failed, partial
    Column("trigger_data", Text, nullable=True),  # JSON
    Column("steps_completed", Integer, nullable=False, server_default=text("0")),
    Column("result", Text, nullable=True),  # JSON
    Column("error", Text, nullable=True),
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    ),
)
