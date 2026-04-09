"""Automation Hub - Feed management API endpoints."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncConnection

from app.api.deps import get_tenant_conn, require_permission
from app.core.response import api_response
from app.services import feed_service

router = APIRouter(prefix="/auto/feed", tags=["auto-feed"])


class FeedItemUpdate(BaseModel):
    """Schema for updating a feed item."""

    is_read: bool | None = None
    is_starred: bool | None = None
    is_saved: bool | None = None


class BulkMarkRead(BaseModel):
    """Schema for bulk marking items as read."""

    item_ids: list[int]


@router.get("", response_model=dict[str, Any])
async def list_feed_items(
    source_id: int | None = None,
    project_id: int | None = None,
    item_type: str | None = None,
    is_read: bool | None = None,
    is_starred: bool | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    skip: int = 0,
    limit: int = 50,
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> dict[str, Any]:
    """List feed items with filtering and pagination."""
    items = await feed_service.get_feed_items(
        conn,
        source_id=source_id,
        project_id=project_id,
        item_type=item_type,
        is_read=is_read,
        is_starred=is_starred,
        date_from=date_from,
        date_to=date_to,
        skip=skip,
        limit=limit,
    )
    return api_response(items)


@router.get("/search", response_model=dict[str, Any])
async def search_feed(
    q: str,
    skip: int = 0,
    limit: int = 50,
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> dict[str, Any]:
    """Search feed items by text query."""
    results = await feed_service.search_feed(conn, query=q, skip=skip, limit=limit)
    return api_response(results)


@router.get("/digest", response_model=dict[str, Any])
async def get_feed_digest(
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> dict[str, Any]:
    """Get a digest summary of recent feed activity."""
    digest = await feed_service.get_digest(conn)
    return api_response(digest)


@router.get("/{item_id}", response_model=dict[str, Any])
async def get_feed_item(
    item_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> dict[str, Any]:
    """Get a feed item by ID."""
    item = await feed_service.get_feed_item(conn, item_id)
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Feed item not found",
        )
    return api_response(item)


@router.patch("/{item_id}", response_model=dict[str, Any])
async def update_feed_item(
    item_id: int,
    data: FeedItemUpdate,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("feed:write")),
) -> dict[str, Any]:
    """Update a feed item (is_read, is_starred, is_saved)."""
    updated = await feed_service.update_feed_item(
        conn, item_id, data.model_dump(exclude_unset=True)
    )
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Feed item not found",
        )
    return api_response(updated)


@router.post("/mark-read", response_model=dict[str, Any])
async def bulk_mark_read(
    data: BulkMarkRead,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("feed:write")),
) -> dict[str, Any]:
    """Bulk mark feed items as read."""
    count = await feed_service.bulk_mark_read(conn, data.item_ids)
    return api_response({"marked_read": count})
