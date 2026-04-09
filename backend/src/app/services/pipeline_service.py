"""Pipeline service for CRUD operations."""

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import delete, insert, select, update
from sqlalchemy.ext.asyncio import AsyncConnection

from app.models.automation_pipelines import (
    automation_pipelines,
    pipeline_executions,
    pipeline_steps,
)


async def get_pipelines(
    conn: AsyncConnection, skip: int = 0, limit: int = 100
) -> list[dict[str, Any]]:
    """Get all pipelines with pagination."""
    result = await conn.execute(
        select(automation_pipelines)
        .order_by(automation_pipelines.c.name)
        .offset(skip)
        .limit(limit)
    )
    return [dict(row._mapping) for row in result.fetchall()]


async def get_pipeline(
    conn: AsyncConnection, pipeline_id: int
) -> dict[str, Any] | None:
    """Get a pipeline by ID, including its steps."""
    result = await conn.execute(
        select(automation_pipelines).where(
            automation_pipelines.c.id == pipeline_id
        )
    )
    row = result.fetchone()
    if not row:
        return None

    pipeline = dict(row._mapping)
    pipeline["steps"] = await get_pipeline_steps(conn, pipeline_id)
    return pipeline


async def create_pipeline(
    conn: AsyncConnection, data: dict[str, Any]
) -> dict[str, Any]:
    """Create a new pipeline."""
    # Serialize trigger_config if it's a dict
    if "trigger_config" in data and isinstance(data["trigger_config"], dict):
        data["trigger_config"] = json.dumps(data["trigger_config"])

    result = await conn.execute(
        insert(automation_pipelines)
        .values(**data)
        .returning(automation_pipelines)
    )
    await conn.commit()
    row = result.fetchone()
    return dict(row._mapping) if row else {}


async def update_pipeline(
    conn: AsyncConnection, pipeline_id: int, data: dict[str, Any]
) -> dict[str, Any] | None:
    """Update a pipeline."""
    data["updated_at"] = datetime.now(timezone.utc)

    # Serialize trigger_config if it's a dict
    if "trigger_config" in data and isinstance(data["trigger_config"], dict):
        data["trigger_config"] = json.dumps(data["trigger_config"])

    result = await conn.execute(
        update(automation_pipelines)
        .where(automation_pipelines.c.id == pipeline_id)
        .values(**data)
        .returning(automation_pipelines)
    )
    await conn.commit()
    row = result.fetchone()
    return dict(row._mapping) if row else None


async def delete_pipeline(conn: AsyncConnection, pipeline_id: int) -> bool:
    """Delete a pipeline and cascade delete its steps."""
    # Delete steps first
    await conn.execute(
        delete(pipeline_steps).where(
            pipeline_steps.c.pipeline_id == pipeline_id
        )
    )
    # Delete executions
    await conn.execute(
        delete(pipeline_executions).where(
            pipeline_executions.c.pipeline_id == pipeline_id
        )
    )
    # Delete pipeline
    result = await conn.execute(
        delete(automation_pipelines).where(
            automation_pipelines.c.id == pipeline_id
        )
    )
    await conn.commit()
    return result.rowcount > 0


async def get_pipeline_steps(
    conn: AsyncConnection, pipeline_id: int
) -> list[dict[str, Any]]:
    """Get all steps for a pipeline, ordered by step_order."""
    result = await conn.execute(
        select(pipeline_steps)
        .where(pipeline_steps.c.pipeline_id == pipeline_id)
        .order_by(pipeline_steps.c.step_order)
    )
    return [dict(row._mapping) for row in result.fetchall()]


async def add_step(
    conn: AsyncConnection, pipeline_id: int, step_data: dict[str, Any]
) -> dict[str, Any]:
    """Add a step to a pipeline."""
    step_data["pipeline_id"] = pipeline_id

    # Serialize JSON fields
    if "input_mapping" in step_data and isinstance(step_data["input_mapping"], dict):
        step_data["input_mapping"] = json.dumps(step_data["input_mapping"])
    if "condition" in step_data and isinstance(step_data["condition"], dict):
        step_data["condition"] = json.dumps(step_data["condition"])

    result = await conn.execute(
        insert(pipeline_steps).values(**step_data).returning(pipeline_steps)
    )
    await conn.commit()
    row = result.fetchone()
    return dict(row._mapping) if row else {}


async def remove_step(conn: AsyncConnection, step_id: int) -> bool:
    """Remove a step from a pipeline."""
    result = await conn.execute(
        delete(pipeline_steps).where(pipeline_steps.c.id == step_id)
    )
    await conn.commit()
    return result.rowcount > 0


async def get_pipeline_executions(
    conn: AsyncConnection, pipeline_id: int, limit: int = 50
) -> list[dict[str, Any]]:
    """Get execution history for a pipeline."""
    result = await conn.execute(
        select(pipeline_executions)
        .where(pipeline_executions.c.pipeline_id == pipeline_id)
        .order_by(pipeline_executions.c.started_at.desc())
        .limit(limit)
    )
    return [dict(row._mapping) for row in result.fetchall()]


async def record_execution(
    conn: AsyncConnection, data: dict[str, Any]
) -> dict[str, Any]:
    """Record a pipeline execution."""
    # Serialize JSON fields
    for field in ("trigger_data", "result"):
        if field in data and isinstance(data[field], dict):
            data[field] = json.dumps(data[field])

    result = await conn.execute(
        insert(pipeline_executions)
        .values(**data)
        .returning(pipeline_executions)
    )
    await conn.commit()
    row = result.fetchone()
    return dict(row._mapping) if row else {}
