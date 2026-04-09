"""Feed item model for the unified feed aggregating all sources."""

from sqlalchemy import (
    Boolean,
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

feed_items = Table(
    "feed_items",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("organization_id", Integer, ForeignKey("organizations.id"), nullable=True),
    Column("source_id", Integer, ForeignKey("sources.id"), nullable=False),
    Column("project_id", Integer, ForeignKey("projects.id"), nullable=True),
    Column("title", Text, nullable=True),
    Column("content", Text, nullable=True),
    Column("url", Text, nullable=True),
    Column("author", String(200), nullable=True),
    Column("published_at", DateTime(timezone=True), nullable=True),
    Column("item_type", String(30), nullable=False),  # issue, discussion, email, tweet, post, rss, webhook
    Column("content_hash", String(64), nullable=True, unique=True),  # SHA256 for deduplication
    Column("ai_summary", Text, nullable=True),
    Column("ai_metadata", Text, nullable=True),  # JSON
    Column("is_read", Boolean, nullable=False, server_default=text("0")),
    Column("is_starred", Boolean, nullable=False, server_default=text("0")),
    Column("is_saved", Boolean, nullable=False, server_default=text("0")),
    Column("is_duplicate", Boolean, nullable=False, server_default=text("0")),
    Column("tags", Text, nullable=True),  # JSON array
    Column("raw_data", Text, nullable=True),  # JSON
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    ),
    Index("ix_feed_items_source_id", "source_id"),
    Index("ix_feed_items_project_id", "project_id"),
    Index("ix_feed_items_published_at", "published_at"),
    Index("ix_feed_items_is_read", "is_read"),
)
