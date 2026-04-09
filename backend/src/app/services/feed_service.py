"""Feed service for CRUD operations, deduplication, and search."""

import hashlib
import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import delete, desc, func, insert, select, update
from sqlalchemy.ext.asyncio import AsyncConnection

from app.models.feed_items import feed_items

# Type alias: services accept both raw AsyncConnection and TenantConnection
Conn = Any


def compute_content_hash(url: str | None, title: str | None, content: str | None) -> str:
    """Compute a SHA256 hash for deduplication.

    Uses URL if available, otherwise falls back to title + first 200 chars of content.
    """
    if url:
        return hashlib.sha256(url.encode()).hexdigest()
    text = f"{title or ''}{(content or '')[:200]}"
    return hashlib.sha256(text.encode()).hexdigest()


async def get_feed_items(
    conn: Conn,
    skip: int = 0,
    limit: int = 50,
    source_id: int | None = None,
    project_id: int | None = None,
    item_type: str | None = None,
    is_read: bool | None = None,
    is_starred: bool | None = None,
    is_saved: bool | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> list[dict[str, Any]]:
    """Get feed items with optional filters and pagination."""
    query = select(feed_items).order_by(desc(feed_items.c.published_at)).offset(skip).limit(limit)

    if source_id is not None:
        query = query.where(feed_items.c.source_id == source_id)
    if project_id is not None:
        query = query.where(feed_items.c.project_id == project_id)
    if item_type is not None:
        query = query.where(feed_items.c.item_type == item_type)
    if is_read is not None:
        query = query.where(feed_items.c.is_read == is_read)
    if is_starred is not None:
        query = query.where(feed_items.c.is_starred == is_starred)
    if is_saved is not None:
        query = query.where(feed_items.c.is_saved == is_saved)
    if date_from is not None:
        query = query.where(feed_items.c.published_at >= date_from)
    if date_to is not None:
        query = query.where(feed_items.c.published_at <= date_to)

    result = await conn.execute(query)
    rows = []
    for row in result.fetchall():
        data = dict(row._mapping)
        _parse_json_fields(data)
        rows.append(data)
    return rows


async def get_feed_item(conn: AsyncConnection, item_id: int) -> dict[str, Any] | None:
    """Get a single feed item by ID."""
    result = await conn.execute(select(feed_items).where(feed_items.c.id == item_id))
    row = result.fetchone()
    if not row:
        return None
    data = dict(row._mapping)
    _parse_json_fields(data)
    return data


async def create_feed_item(conn: AsyncConnection, data: dict[str, Any]) -> dict[str, Any]:
    """Create a feed item with deduplication via content_hash.

    Returns the existing item if a duplicate is found (is_duplicate=True added to result).
    """
    # Compute content hash for dedup
    content_hash = compute_content_hash(
        data.get("url"), data.get("title"), data.get("content")
    )
    data["content_hash"] = content_hash

    # Check for duplicate
    existing = await conn.execute(
        select(feed_items).where(feed_items.c.content_hash == content_hash)
    )
    existing_row = existing.fetchone()
    if existing_row:
        result_data = dict(existing_row._mapping)
        result_data["is_duplicate"] = True
        _parse_json_fields(result_data)
        return result_data

    # Serialize JSON fields
    _serialize_json_fields(data)

    result = await conn.execute(insert(feed_items).values(**data).returning(feed_items))
    await conn.commit()
    row = result.fetchone()
    if not row:
        return {}
    out = dict(row._mapping)
    _parse_json_fields(out)
    return out


async def update_feed_item(
    conn: AsyncConnection, item_id: int, data: dict[str, Any]
) -> dict[str, Any] | None:
    """Update a feed item (typically read/star/save status)."""
    _serialize_json_fields(data)
    result = await conn.execute(
        update(feed_items)
        .where(feed_items.c.id == item_id)
        .values(**data)
        .returning(feed_items)
    )
    await conn.commit()
    row = result.fetchone()
    if not row:
        return None
    out = dict(row._mapping)
    _parse_json_fields(out)
    return out


async def mark_feed_read(
    conn: AsyncConnection,
    item_ids: list[int] | None = None,
    source_id: int | None = None,
    project_id: int | None = None,
) -> int:
    """Bulk mark feed items as read. Filter by IDs, source, or project."""
    query = update(feed_items).values(is_read=True)

    if item_ids:
        query = query.where(feed_items.c.id.in_(item_ids))
    elif source_id is not None:
        query = query.where(feed_items.c.source_id == source_id)
    elif project_id is not None:
        query = query.where(feed_items.c.project_id == project_id)
    else:
        # Mark all as read
        pass

    result = await conn.execute(query)
    await conn.commit()
    return result.rowcount


async def search_feed(
    conn: Conn,
    query: str = "",
    query_text: str = "",
    skip: int = 0,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """Search feed items using LIKE (SQLite FTS-like search)."""
    search_text = query or query_text
    pattern = f"%{search_text}%"
    query = (
        select(feed_items)
        .where(
            (feed_items.c.title.ilike(pattern))
            | (feed_items.c.content.ilike(pattern))
            | (feed_items.c.author.ilike(pattern))
            | (feed_items.c.ai_summary.ilike(pattern))
        )
        .order_by(desc(feed_items.c.published_at))
        .offset(skip)
        .limit(limit)
    )
    result = await conn.execute(query)
    rows = []
    for row in result.fetchall():
        data = dict(row._mapping)
        _parse_json_fields(data)
        rows.append(data)
    return rows


async def get_feed_digest(conn: Conn) -> list[dict[str, Any]]:
    """Get count of unread items per source."""
    query = (
        select(
            feed_items.c.source_id,
            func.count().label("unread_count"),
        )
        .where(feed_items.c.is_read == False)  # noqa: E712
        .group_by(feed_items.c.source_id)
    )
    result = await conn.execute(query)
    return [dict(row._mapping) for row in result.fetchall()]


def _parse_json_fields(data: dict[str, Any]) -> None:
    """Parse JSON string fields into dicts/lists."""
    for field in ("ai_metadata", "tags", "raw_data"):
        if data.get(field) and isinstance(data[field], str):
            try:
                data[field] = json.loads(data[field])
            except json.JSONDecodeError:
                pass


def _serialize_json_fields(data: dict[str, Any]) -> None:
    """Serialize dict/list fields into JSON strings for storage."""
    for field in ("ai_metadata", "tags", "raw_data"):
        if field in data and data[field] is not None and not isinstance(data[field], str):
            data[field] = json.dumps(data[field])


# Aliases used by the router
get_digest = get_feed_digest
bulk_mark_read = mark_feed_read
