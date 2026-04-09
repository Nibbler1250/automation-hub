"""Project service for CRUD operations."""

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import delete, desc, func, insert, select, update
from sqlalchemy.ext.asyncio import AsyncConnection

from app.models.auto_automations import auto_automations
from app.models.jobs import jobs
from app.models.projects import projects
from app.models.sources import sources


async def get_projects(
    conn: AsyncConnection, skip: int = 0, limit: int = 100
) -> list[dict[str, Any]]:
    """Get all projects with pagination."""
    result = await conn.execute(
        select(projects).order_by(projects.c.name).offset(skip).limit(limit)
    )
    return [dict(row._mapping) for row in result.fetchall()]


async def get_project(conn: AsyncConnection, project_id: int) -> dict[str, Any] | None:
    """Get a project by ID."""
    result = await conn.execute(select(projects).where(projects.c.id == project_id))
    row = result.fetchone()
    return dict(row._mapping) if row else None


async def create_project(conn: AsyncConnection, data: dict[str, Any]) -> dict[str, Any]:
    """Create a new project."""
    result = await conn.execute(insert(projects).values(**data).returning(projects))
    await conn.commit()
    row = result.fetchone()
    return dict(row._mapping) if row else {}


async def update_project(
    conn: AsyncConnection, project_id: int, data: dict[str, Any]
) -> dict[str, Any] | None:
    """Update a project."""
    data["updated_at"] = datetime.now(timezone.utc)
    result = await conn.execute(
        update(projects)
        .where(projects.c.id == project_id)
        .values(**data)
        .returning(projects)
    )
    await conn.commit()
    row = result.fetchone()
    return dict(row._mapping) if row else None


async def delete_project(conn: AsyncConnection, project_id: int) -> bool:
    """Delete a project."""
    result = await conn.execute(delete(projects).where(projects.c.id == project_id))
    await conn.commit()
    return result.rowcount > 0


async def get_project_detail(
    conn: AsyncConnection, project_id: int
) -> dict[str, Any] | None:
    """Get a project with related jobs, sources, and automations."""
    project = await get_project(conn, project_id)
    if not project:
        return None

    # Get related jobs
    jobs_result = await conn.execute(
        select(jobs).where(jobs.c.project_id == project_id).order_by(jobs.c.name)
    )
    project["jobs"] = [dict(row._mapping) for row in jobs_result.fetchall()]

    # Get related sources
    sources_result = await conn.execute(
        select(sources).where(sources.c.project_id == project_id).order_by(sources.c.name)
    )
    project["sources"] = [dict(row._mapping) for row in sources_result.fetchall()]

    # Get related automations
    automations_result = await conn.execute(
        select(auto_automations)
        .where(auto_automations.c.project_id == project_id)
        .order_by(auto_automations.c.name)
    )
    project["automations"] = [dict(row._mapping) for row in automations_result.fetchall()]

    # Get counts
    project["job_count"] = len(project["jobs"])
    project["source_count"] = len(project["sources"])
    project["automation_count"] = len(project["automations"])

    return project
