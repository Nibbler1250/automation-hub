"""Modèle audit_logs pour le suivi des actions."""

from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Table,
    Text,
    text,
)

from app.db.database import metadata

audit_logs = Table(
    "audit_logs",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column(
        "organization_id",
        Integer,
        ForeignKey("organizations.id"),
        nullable=True,
    ),
    Column(
        "user_id",
        Integer,
        ForeignKey("users.id"),
        nullable=True,
    ),
    Column("action", String(50), nullable=False),
    Column("resource_type", String(50), nullable=False),
    Column("resource_id", Integer, nullable=True),
    Column("payload", Text, nullable=True),
    Column("ip_address", String(50), nullable=True),
    Column("user_agent", String(500), nullable=True),
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    ),
    Index("ix_audit_org_created", "organization_id", "created_at"),
    Index("ix_audit_user", "user_id"),
    Index("ix_audit_resource", "resource_type", "resource_id"),
)
