"""Machine model for SSH-monitored servers."""

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Table, Text, text

from app.db.database import metadata

machines = Table(
    "machines",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("organization_id", Integer, ForeignKey("organizations.id"), nullable=True),
    Column("name", String(100), unique=True, nullable=False),
    Column("hostname", String(100), nullable=False),
    Column("ssh_user", String(50), nullable=False, server_default=text("'simon'")),
    Column("ssh_port", Integer, nullable=False, server_default=text("22")),
    Column("status", String(20), nullable=False, server_default=text("'unknown'")),
    Column("last_seen_at", DateTime(timezone=True), nullable=True),
    Column("os_info", Text, nullable=True),
    Column("is_active", Boolean, nullable=False, server_default=text("1")),
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    ),
    Column("updated_at", DateTime(timezone=True), nullable=True),
)
