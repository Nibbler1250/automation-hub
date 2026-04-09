"""Automation Hub - Data source management API endpoints."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncConnection

from app.api.deps import get_tenant_conn, require_permission
from app.core.response import api_response
from app.services import source_service

router = APIRouter(prefix="/auto/sources", tags=["auto-sources"])


class SourceCreate(BaseModel):
    """Schema for creating a data source."""

    name: str
    source_type: str  # rss, api, webhook, scraper, github, gmail
    project_id: int | None = None
    config: dict[str, Any] | None = None
    ai_config: dict[str, Any] | None = None
    is_active: bool = True
    poll_schedule: str | None = None


class SourceUpdate(BaseModel):
    """Schema for updating a data source."""

    name: str | None = None
    config: dict[str, Any] | None = None
    ai_config: dict[str, Any] | None = None
    is_active: bool | None = None
    poll_schedule: str | None = None


@router.get("", response_model=dict[str, Any])
async def list_sources(
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> dict[str, Any]:
    """List all data sources."""
    sources = await source_service.get_sources(conn)
    return api_response(sources)


@router.get("/{source_id}", response_model=dict[str, Any])
async def get_source(
    source_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> dict[str, Any]:
    """Get a data source by ID."""
    source = await source_service.get_source(conn, source_id)
    if not source:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Source not found",
        )
    return api_response(source)


@router.post("", response_model=dict[str, Any], status_code=status.HTTP_201_CREATED)
async def create_source(
    data: SourceCreate,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("sources:write")),
) -> dict[str, Any]:
    """Create a new data source."""
    source = await source_service.create_source(conn, data.model_dump(exclude_none=True))
    return api_response(source)


@router.patch("/{source_id}", response_model=dict[str, Any])
async def update_source(
    source_id: int,
    data: SourceUpdate,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("sources:write")),
) -> dict[str, Any]:
    """Update a data source."""
    updated = await source_service.update_source(
        conn, source_id, data.model_dump(exclude_unset=True)
    )
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Source not found",
        )
    return api_response(updated)


@router.delete("/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_source(
    source_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("sources:write")),
) -> None:
    """Delete a data source."""
    deleted = await source_service.delete_source(conn, source_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Source not found",
        )


@router.post("/{source_id}/poll", response_model=dict[str, Any])
async def poll_source_now(
    source_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("sources:poll")),
) -> dict[str, Any]:
    """Trigger an immediate poll of a data source."""
    source = await source_service.get_source(conn, source_id)
    if not source:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Source not found",
        )

    try:
        result = await source_service.poll_source(conn, source_id)
        return api_response(result)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to poll source: {str(e)}",
        )


@router.post("/{source_id}/enable", response_model=dict[str, Any])
async def enable_source(
    source_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("sources:write")),
) -> dict[str, Any]:
    """Enable a data source."""
    result = await source_service.set_source_enabled(conn, source_id, enabled=True)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Source not found",
        )
    return api_response(result)


@router.post("/{source_id}/disable", response_model=dict[str, Any])
async def disable_source(
    source_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("sources:write")),
) -> dict[str, Any]:
    """Disable a data source."""
    result = await source_service.set_source_enabled(conn, source_id, enabled=False)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Source not found",
        )
    return api_response(result)
