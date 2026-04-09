"""Automation service for CRUD operations on auto_automations and automation_results."""

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import delete, desc, insert, select, update
from sqlalchemy.ext.asyncio import AsyncConnection

from app.models.auto_automations import auto_automations, automation_results


async def get_automations(
    conn: AsyncConnection,
    skip: int = 0,
    limit: int = 100,
    project_id: int | None = None,
    automation_type: str | None = None,
    active_only: bool = False,
) -> list[dict[str, Any]]:
    """Get all automations with optional filters and pagination."""
    query = (
        select(auto_automations)
        .order_by(auto_automations.c.name)
        .offset(skip)
        .limit(limit)
    )
    if project_id is not None:
        query = query.where(auto_automations.c.project_id == project_id)
    if automation_type is not None:
        query = query.where(auto_automations.c.automation_type == automation_type)
    if active_only:
        query = query.where(auto_automations.c.is_active == True)  # noqa: E712
    result = await conn.execute(query)
    rows = []
    for row in result.fetchall():
        data = dict(row._mapping)
        _parse_json_fields(data)
        rows.append(data)
    return rows


async def get_automation(
    conn: AsyncConnection, automation_id: int
) -> dict[str, Any] | None:
    """Get an automation by ID."""
    result = await conn.execute(
        select(auto_automations).where(auto_automations.c.id == automation_id)
    )
    row = result.fetchone()
    if not row:
        return None
    data = dict(row._mapping)
    _parse_json_fields(data)
    return data


async def create_automation(
    conn: AsyncConnection, data: dict[str, Any]
) -> dict[str, Any]:
    """Create a new automation."""
    _serialize_json_fields(data)
    result = await conn.execute(
        insert(auto_automations).values(**data).returning(auto_automations)
    )
    await conn.commit()
    row = result.fetchone()
    if not row:
        return {}
    out = dict(row._mapping)
    _parse_json_fields(out)
    return out


async def update_automation(
    conn: AsyncConnection, automation_id: int, data: dict[str, Any]
) -> dict[str, Any] | None:
    """Update an automation."""
    _serialize_json_fields(data)
    data["updated_at"] = datetime.now(timezone.utc)
    result = await conn.execute(
        update(auto_automations)
        .where(auto_automations.c.id == automation_id)
        .values(**data)
        .returning(auto_automations)
    )
    await conn.commit()
    row = result.fetchone()
    if not row:
        return None
    out = dict(row._mapping)
    _parse_json_fields(out)
    return out


async def delete_automation(conn: AsyncConnection, automation_id: int) -> bool:
    """Delete an automation and its results."""
    await conn.execute(
        delete(automation_results).where(
            automation_results.c.automation_id == automation_id
        )
    )
    result = await conn.execute(
        delete(auto_automations).where(auto_automations.c.id == automation_id)
    )
    await conn.commit()
    return result.rowcount > 0


async def get_automation_results(
    conn: AsyncConnection,
    automation_id: int,
    skip: int = 0,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """Get execution results for an automation."""
    result = await conn.execute(
        select(automation_results)
        .where(automation_results.c.automation_id == automation_id)
        .order_by(desc(automation_results.c.started_at))
        .offset(skip)
        .limit(limit)
    )
    rows = []
    for row in result.fetchall():
        data = dict(row._mapping)
        _parse_result_json(data)
        rows.append(data)
    return rows


async def record_automation_result(
    conn: AsyncConnection, data: dict[str, Any]
) -> dict[str, Any]:
    """Record an automation execution result."""
    _serialize_result_json(data)
    result = await conn.execute(
        insert(automation_results).values(**data).returning(automation_results)
    )

    # Update automation's last_run_at and last_result
    update_data: dict[str, Any] = {
        "last_run_at": data.get("started_at", datetime.now(timezone.utc)),
        "updated_at": datetime.now(timezone.utc),
    }
    if "status" in data:
        last_result = {"status": data["status"]}
        if "error" in data and data["error"]:
            last_result["error"] = data["error"]
        update_data["last_result"] = json.dumps(last_result)

    await conn.execute(
        update(auto_automations)
        .where(auto_automations.c.id == data["automation_id"])
        .values(**update_data)
    )
    await conn.commit()
    row = result.fetchone()
    if not row:
        return {}
    out = dict(row._mapping)
    _parse_result_json(out)
    return out


def _parse_json_fields(data: dict[str, Any]) -> None:
    """Parse JSON string fields on automation records."""
    for field in ("config", "ai_config", "action_config", "last_result"):
        if data.get(field) and isinstance(data[field], str):
            try:
                data[field] = json.loads(data[field])
            except json.JSONDecodeError:
                pass


def _serialize_json_fields(data: dict[str, Any]) -> None:
    """Serialize dict fields to JSON strings for storage."""
    for field in ("config", "ai_config", "action_config", "last_result"):
        if field in data and data[field] is not None and not isinstance(data[field], str):
            data[field] = json.dumps(data[field])


def _parse_result_json(data: dict[str, Any]) -> None:
    """Parse JSON fields on automation_results records."""
    for field in ("input_data", "ai_response", "actions_executed"):
        if data.get(field) and isinstance(data[field], str):
            try:
                data[field] = json.loads(data[field])
            except json.JSONDecodeError:
                pass


def _serialize_result_json(data: dict[str, Any]) -> None:
    """Serialize dict fields on automation_results records."""
    for field in ("input_data", "ai_response", "actions_executed"):
        if field in data and data[field] is not None and not isinstance(data[field], str):
            data[field] = json.dumps(data[field])
