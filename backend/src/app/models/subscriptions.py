"""Subscription management models."""

from sqlalchemy import Boolean, Column, DateTime, Float, Integer, String, Table, Text, text
from sqlalchemy.sql import func

from app.db.database import metadata

subscriptions = Table(
    "subscriptions",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("organization_id", Integer, nullable=True),
    Column("name", String(200), nullable=False),
    Column("provider", String(200), nullable=True),
    Column("category", String(50), nullable=False, server_default=text("'other'")),
    Column("amount", Float, nullable=False),
    Column("currency", String(3), nullable=False, server_default=text("'CAD'")),
    Column("billing_cycle", String(20), nullable=False, server_default=text("'monthly'")),
    Column("status", String(20), nullable=False, server_default=text("'active'")),
    Column("start_date", String(10), nullable=True),
    Column("next_renewal", String(10), nullable=True),
    Column("cancel_url", Text, nullable=True),
    Column("notes", Text, nullable=True),
    Column("notify_before_days", Integer, nullable=True, server_default=text("7")),
    Column("auto_renew", Boolean, nullable=False, server_default=text("1")),
    Column("created_at", DateTime, server_default=func.now()),
    Column("updated_at", DateTime, server_default=func.now(), onupdate=func.now()),
)
