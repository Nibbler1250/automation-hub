"""Modèle utilisateur pour l'authentification."""

from sqlalchemy import Boolean, Column, DateTime, Integer, String, Table, text

from app.db.database import metadata

users = Table(
    "users",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("username", String(50), unique=True, nullable=False),
    Column("email", String(200), unique=True, nullable=False),
    Column("password_hash", String(200), nullable=False),
    Column("display_name", String(100), nullable=True),
    Column("is_active", Boolean, nullable=False, server_default=text("1")),
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    ),
    Column("updated_at", DateTime(timezone=True), nullable=True),
)
