"""Project model for organizing jobs, sources, and automations."""

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Table, Text, text

from app.db.database import metadata

projects = Table(
    "projects",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("organization_id", Integer, ForeignKey("organizations.id"), nullable=True),
    Column("name", String(100), unique=True, nullable=False),
    Column("description", Text, nullable=True),
    Column("icon", String(50), nullable=True),
    Column("color", String(20), nullable=True),
    Column("is_active", Boolean, nullable=False, server_default=text("1")),
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    ),
    Column("updated_at", DateTime(timezone=True), nullable=True),
)
