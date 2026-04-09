"""Modèles organisation et membres pour le multi-tenant."""

from sqlalchemy import (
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

organizations = Table(
    "organizations",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("name", String(100), nullable=False),
    Column("slug", String(100), unique=True, nullable=False),
    Column("settings", Text, nullable=False, server_default=text("'{}'")),
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    ),
)

organization_members = Table(
    "organization_members",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("user_id", Integer, ForeignKey("users.id"), nullable=False),
    Column("organization_id", Integer, ForeignKey("organizations.id"), nullable=False),
    Column("role", String(20), nullable=False, server_default=text("'viewer'")),
    UniqueConstraint("user_id", "organization_id", name="uq_org_members_user_org"),
)
