"""Automation Hub - Project management API endpoints."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncConnection

from app.api.deps import get_tenant_conn, require_permission
from app.core.response import api_response
from app.services import project_service

router = APIRouter(prefix="/auto/projects", tags=["auto-projects"])


class ProjectCreate(BaseModel):
    """Schema for creating a project."""

    name: str
    description: str | None = None
    color: str | None = None
    icon: str | None = None


class ProjectUpdate(BaseModel):
    """Schema for updating a project."""

    name: str | None = None
    description: str | None = None
    color: str | None = None
    icon: str | None = None
    is_active: bool | None = None


@router.get("", response_model=dict[str, Any])
async def list_projects(
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> dict[str, Any]:
    """List all projects."""
    projects = await project_service.get_projects(conn)
    return api_response(projects)


@router.get("/{project_id}", response_model=dict[str, Any])
async def get_project(
    project_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> dict[str, Any]:
    """Get a project by ID with detail (jobs, sources, automations)."""
    project = await project_service.get_project_detail(conn, project_id)
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        )
    return api_response(project)


@router.post("", response_model=dict[str, Any], status_code=status.HTTP_201_CREATED)
async def create_project(
    data: ProjectCreate,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("projects:write")),
) -> dict[str, Any]:
    """Create a new project."""
    project = await project_service.create_project(conn, data.model_dump())
    return api_response(project)


@router.patch("/{project_id}", response_model=dict[str, Any])
async def update_project(
    project_id: int,
    data: ProjectUpdate,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("projects:write")),
) -> dict[str, Any]:
    """Update a project."""
    updated = await project_service.update_project(
        conn, project_id, data.model_dump(exclude_unset=True)
    )
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        )
    return api_response(updated)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("projects:write")),
) -> None:
    """Delete a project."""
    deleted = await project_service.delete_project(conn, project_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        )
