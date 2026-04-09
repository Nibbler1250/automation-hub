"""Connector model for external data source connections."""

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Table, Text, text

from app.db.database import metadata

connectors = Table(
    "connectors",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("organization_id", Integer, ForeignKey("organizations.id"), nullable=True),
    Column("name", String(200), nullable=False),
    Column("connector_type", String(50), nullable=False),  # gmail, imap, outlook, webhook, rss
    Column("config", Text, nullable=False, server_default=text("'{}'")),  # JSON
    Column("is_active", Boolean, nullable=False, server_default=text("1")),
    Column("last_sync_at", DateTime(timezone=True), nullable=True),
    Column("last_error", Text, nullable=True),
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    ),
    Column("updated_at", DateTime(timezone=True), nullable=True),
)
