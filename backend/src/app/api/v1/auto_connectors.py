"""Automation Hub - Connector management API endpoints."""

from dataclasses import asdict
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncConnection

from app.api.deps import get_tenant_conn, require_permission
from app.core.response import api_response
from app.schemas.connector import ConnectorCreate, ConnectorUpdate
from app.services import connector_service
from app.services.connectors.registry import get_available_types

router = APIRouter(prefix="/auto/connectors", tags=["auto-connectors"])


@router.get("", response_model=dict[str, Any])
async def list_connectors(
    connector_type: str | None = None,
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> dict[str, Any]:
    """List all connectors with optional type filter."""
    items = await connector_service.get_connectors(
        conn, connector_type=connector_type
    )
    return api_response(items)


@router.get("/types", response_model=dict[str, Any])
async def list_connector_types() -> dict[str, Any]:
    """Get available connector types and their config schemas."""
    return api_response(get_available_types())


@router.get("/{connector_id}", response_model=dict[str, Any])
async def get_connector(
    connector_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> dict[str, Any]:
    """Get a connector by ID."""
    item = await connector_service.get_connector_by_id(conn, connector_id)
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Connector not found",
        )
    return api_response(item)


@router.post("", response_model=dict[str, Any], status_code=status.HTTP_201_CREATED)
async def create_connector(
    data: ConnectorCreate,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("connectors:write")),
) -> dict[str, Any]:
    """Create a new connector."""
    item = await connector_service.create_connector(conn, data.model_dump())
    return api_response(item)


@router.patch("/{connector_id}", response_model=dict[str, Any])
async def update_connector(
    connector_id: int,
    data: ConnectorUpdate,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("connectors:write")),
) -> dict[str, Any]:
    """Update a connector."""
    updated = await connector_service.update_connector(
        conn, connector_id, data.model_dump(exclude_unset=True)
    )
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Connector not found",
        )
    return api_response(updated)


@router.delete("/{connector_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_connector(
    connector_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("connectors:write")),
) -> None:
    """Delete a connector."""
    deleted = await connector_service.delete_connector(conn, connector_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Connector not found",
        )


@router.post("/{connector_id}/test", response_model=dict[str, Any])
async def test_connector(
    connector_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("connectors:write")),
) -> dict[str, Any]:
    """Test a connector's connection."""
    try:
        result = await connector_service.test_connector_connection(conn, connector_id)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )
    return api_response(result)


@router.post("/{connector_id}/sync", response_model=dict[str, Any])
async def sync_connector(
    connector_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("connectors:write")),
) -> dict[str, Any]:
    """Manually trigger a connector sync."""
    try:
        items = await connector_service.sync_connector(conn, connector_id)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )
    except RuntimeError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(e),
        )
    return api_response(
        {
            "items_fetched": len(items),
            "items": [asdict(item) for item in items[:50]],  # Cap preview at 50
        }
    )
