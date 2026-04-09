"""Source service for CRUD operations."""

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import delete, insert, select, update
from sqlalchemy.ext.asyncio import AsyncConnection

from app.models.sources import sources


async def get_sources(
    conn: AsyncConnection,
    skip: int = 0,
    limit: int = 100,
    project_id: int | None = None,
    source_type: str | None = None,
    active_only: bool = False,
) -> list[dict[str, Any]]:
    """Get all sources with optional filters and pagination."""
    query = select(sources).order_by(sources.c.name).offset(skip).limit(limit)
    if project_id is not None:
        query = query.where(sources.c.project_id == project_id)
    if source_type is not None:
        query = query.where(sources.c.source_type == source_type)
    if active_only:
        query = query.where(sources.c.is_active == True)  # noqa: E712
    result = await conn.execute(query)
    rows = []
    for row in result.fetchall():
        data = dict(row._mapping)
        # Parse JSON fields
        if data.get("config") and isinstance(data["config"], str):
            try:
                data["config"] = json.loads(data["config"])
            except json.JSONDecodeError:
                pass
        if data.get("ai_config") and isinstance(data["ai_config"], str):
            try:
                data["ai_config"] = json.loads(data["ai_config"])
            except json.JSONDecodeError:
                pass
        rows.append(data)
    return rows


async def get_source(conn: AsyncConnection, source_id: int) -> dict[str, Any] | None:
    """Get a source by ID."""
    result = await conn.execute(select(sources).where(sources.c.id == source_id))
    row = result.fetchone()
    if not row:
        return None
    data = dict(row._mapping)
    if data.get("config") and isinstance(data["config"], str):
        try:
            data["config"] = json.loads(data["config"])
        except json.JSONDecodeError:
            pass
    if data.get("ai_config") and isinstance(data["ai_config"], str):
        try:
            data["ai_config"] = json.loads(data["ai_config"])
        except json.JSONDecodeError:
            pass
    return data


async def create_source(conn: AsyncConnection, data: dict[str, Any]) -> dict[str, Any]:
    """Create a new source."""
    # Serialize JSON fields
    if "config" in data and not isinstance(data["config"], str):
        data["config"] = json.dumps(data["config"])
    if "ai_config" in data and data["ai_config"] is not None and not isinstance(data["ai_config"], str):
        data["ai_config"] = json.dumps(data["ai_config"])

    result = await conn.execute(insert(sources).values(**data).returning(sources))
    await conn.commit()
    row = result.fetchone()
    if not row:
        return {}
    out = dict(row._mapping)
    if out.get("config") and isinstance(out["config"], str):
        try:
            out["config"] = json.loads(out["config"])
        except json.JSONDecodeError:
            pass
    if out.get("ai_config") and isinstance(out["ai_config"], str):
        try:
            out["ai_config"] = json.loads(out["ai_config"])
        except json.JSONDecodeError:
            pass
    return out


async def update_source(
    conn: AsyncConnection, source_id: int, data: dict[str, Any]
) -> dict[str, Any] | None:
    """Update a source."""
    # Serialize JSON fields
    if "config" in data and not isinstance(data["config"], str):
        data["config"] = json.dumps(data["config"])
    if "ai_config" in data and data["ai_config"] is not None and not isinstance(data["ai_config"], str):
        data["ai_config"] = json.dumps(data["ai_config"])

    data["updated_at"] = datetime.now(timezone.utc)
    result = await conn.execute(
        update(sources)
        .where(sources.c.id == source_id)
        .values(**data)
        .returning(sources)
    )
    await conn.commit()
    row = result.fetchone()
    if not row:
        return None
    out = dict(row._mapping)
    if out.get("config") and isinstance(out["config"], str):
        try:
            out["config"] = json.loads(out["config"])
        except json.JSONDecodeError:
            pass
    if out.get("ai_config") and isinstance(out["ai_config"], str):
        try:
            out["ai_config"] = json.loads(out["ai_config"])
        except json.JSONDecodeError:
            pass
    return out


async def delete_source(conn: AsyncConnection, source_id: int) -> bool:
    """Delete a source."""
    result = await conn.execute(delete(sources).where(sources.c.id == source_id))
    await conn.commit()
    return result.rowcount > 0


async def set_source_enabled(
    conn: AsyncConnection, source_id: int, enabled: bool
) -> dict[str, Any] | None:
    """Enable or disable a source."""
    return await update_source(conn, source_id, {"is_active": enabled})


async def poll_source(conn: AsyncConnection, source_id: int) -> dict[str, Any]:
    """Trigger an immediate poll of a source (stub — returns updated last_polled_at)."""
    now = datetime.now(timezone.utc)
    result = await conn.execute(
        update(sources)
        .where(sources.c.id == source_id)
        .values(last_polled_at=now)
        .returning(sources)
    )
    await conn.commit()
    row = result.fetchone()
    if not row:
        return {"status": "not_found"}
    return {"status": "polled", "last_polled_at": now.isoformat()}
