"""Connector service for CRUD operations and sync."""

import json
import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import delete, insert, select, update
from sqlalchemy.ext.asyncio import AsyncConnection

from app.models.connectors import connectors
from app.services.connectors.base import ConnectorItem
from app.services.connectors.registry import get_connector

logger = logging.getLogger(__name__)


async def get_connectors(
    conn: AsyncConnection,
    skip: int = 0,
    limit: int = 100,
    connector_type: str | None = None,
) -> list[dict[str, Any]]:
    """Get all connectors with optional type filter."""
    query = select(connectors).order_by(connectors.c.name).offset(skip).limit(limit)
    if connector_type:
        query = query.where(connectors.c.connector_type == connector_type)
    result = await conn.execute(query)
    rows = [dict(row._mapping) for row in result.fetchall()]
    # Don't expose raw config (contains secrets)
    for row in rows:
        row["config"] = _redact_config(row.get("config", "{}"))
    return rows


async def get_connector_by_id(
    conn: AsyncConnection, connector_id: int
) -> dict[str, Any] | None:
    """Get a connector by ID."""
    result = await conn.execute(
        select(connectors).where(connectors.c.id == connector_id)
    )
    row = result.fetchone()
    if not row:
        return None
    data = dict(row._mapping)
    data["config"] = _redact_config(data.get("config", "{}"))
    return data


async def create_connector(
    conn: AsyncConnection, data: dict[str, Any]
) -> dict[str, Any]:
    """Create a new connector."""
    if "config" in data and isinstance(data["config"], dict):
        data["config"] = json.dumps(data["config"])
    result = await conn.execute(
        insert(connectors).values(**data).returning(connectors)
    )
    await conn.commit()
    row = result.fetchone()
    created = dict(row._mapping) if row else {}
    created["config"] = _redact_config(created.get("config", "{}"))
    return created


async def update_connector(
    conn: AsyncConnection, connector_id: int, data: dict[str, Any]
) -> dict[str, Any] | None:
    """Update a connector."""
    data["updated_at"] = datetime.now(timezone.utc)
    if "config" in data and isinstance(data["config"], dict):
        data["config"] = json.dumps(data["config"])
    result = await conn.execute(
        update(connectors)
        .where(connectors.c.id == connector_id)
        .values(**data)
        .returning(connectors)
    )
    await conn.commit()
    row = result.fetchone()
    if not row:
        return None
    updated = dict(row._mapping)
    updated["config"] = _redact_config(updated.get("config", "{}"))
    return updated


async def delete_connector(conn: AsyncConnection, connector_id: int) -> bool:
    """Delete a connector."""
    result = await conn.execute(
        delete(connectors).where(connectors.c.id == connector_id)
    )
    await conn.commit()
    return result.rowcount > 0


async def sync_connector(
    conn: AsyncConnection, connector_id: int
) -> list[ConnectorItem]:
    """Run a sync on a connector, fetching new items."""
    # Get full config (not redacted)
    result = await conn.execute(
        select(connectors).where(connectors.c.id == connector_id)
    )
    row = result.fetchone()
    if not row:
        raise ValueError(f"Connector {connector_id} not found")

    data = dict(row._mapping)
    config = json.loads(data.get("config", "{}"))
    connector_type = data["connector_type"]
    last_sync = data.get("last_sync_at")

    connector = get_connector(connector_type)

    try:
        items = await connector.fetch_items(config, since=last_sync)
        # Update last_sync_at and clear error
        await conn.execute(
            update(connectors)
            .where(connectors.c.id == connector_id)
            .values(
                last_sync_at=datetime.now(timezone.utc),
                last_error=None,
                updated_at=datetime.now(timezone.utc),
            )
        )
        await conn.commit()
        return items
    except Exception as e:
        logger.exception("Connector sync failed for %s", connector_id)
        await conn.execute(
            update(connectors)
            .where(connectors.c.id == connector_id)
            .values(
                last_error=str(e),
                updated_at=datetime.now(timezone.utc),
            )
        )
        await conn.commit()
        raise


async def test_connector_connection(
    conn: AsyncConnection, connector_id: int
) -> dict[str, Any]:
    """Test a connector's connection."""
    result = await conn.execute(
        select(connectors).where(connectors.c.id == connector_id)
    )
    row = result.fetchone()
    if not row:
        raise ValueError(f"Connector {connector_id} not found")

    data = dict(row._mapping)
    config = json.loads(data.get("config", "{}"))
    connector_type = data["connector_type"]

    connector = get_connector(connector_type)
    return await connector.test_connection(config)


def _redact_config(config_str: str) -> dict[str, Any]:
    """Redact sensitive fields from config JSON."""
    try:
        config = json.loads(config_str) if isinstance(config_str, str) else config_str
    except (json.JSONDecodeError, TypeError):
        return {}

    sensitive_keys = {"client_secret", "refresh_token", "password", "api_key", "token"}
    redacted = {}
    for key, value in config.items():
        if key in sensitive_keys and isinstance(value, str) and len(value) > 4:
            redacted[key] = value[:4] + "****"
        else:
            redacted[key] = value
    return redacted
