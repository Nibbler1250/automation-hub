"""AI Skill service for CRUD operations."""

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import delete, insert, select, update
from sqlalchemy.ext.asyncio import AsyncConnection

from app.models.ai_skills import ai_skills


async def get_skills(
    conn: AsyncConnection, skip: int = 0, limit: int = 100
) -> list[dict[str, Any]]:
    """Get all AI skills with pagination."""
    result = await conn.execute(
        select(ai_skills).order_by(ai_skills.c.name).offset(skip).limit(limit)
    )
    return [dict(row._mapping) for row in result.fetchall()]


async def get_skill(conn: AsyncConnection, skill_id: int) -> dict[str, Any] | None:
    """Get a skill by ID."""
    result = await conn.execute(select(ai_skills).where(ai_skills.c.id == skill_id))
    row = result.fetchone()
    return dict(row._mapping) if row else None


async def get_skill_by_name(conn: AsyncConnection, name: str) -> dict[str, Any] | None:
    """Get a skill by its unique name."""
    result = await conn.execute(select(ai_skills).where(ai_skills.c.name == name))
    row = result.fetchone()
    return dict(row._mapping) if row else None


async def create_skill(conn: AsyncConnection, data: dict[str, Any]) -> dict[str, Any]:
    """Create a new AI skill."""
    result = await conn.execute(insert(ai_skills).values(**data).returning(ai_skills))
    await conn.commit()
    row = result.fetchone()
    return dict(row._mapping) if row else {}


async def update_skill(
    conn: AsyncConnection, skill_id: int, data: dict[str, Any]
) -> dict[str, Any] | None:
    """Update an AI skill."""
    data["updated_at"] = datetime.now(timezone.utc)
    result = await conn.execute(
        update(ai_skills)
        .where(ai_skills.c.id == skill_id)
        .values(**data)
        .returning(ai_skills)
    )
    await conn.commit()
    row = result.fetchone()
    return dict(row._mapping) if row else None


async def delete_skill(conn: AsyncConnection, skill_id: int) -> bool:
    """Delete an AI skill."""
    result = await conn.execute(delete(ai_skills).where(ai_skills.c.id == skill_id))
    await conn.commit()
    return result.rowcount > 0
