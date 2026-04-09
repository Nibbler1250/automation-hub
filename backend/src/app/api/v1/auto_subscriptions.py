"""Endpoints pour la gestion des abonnements."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncConnection

from app.api.deps import get_current_org, require_permission, get_tenant_conn
from app.core.response import api_response
from app.services import subscription_service

router = APIRouter(prefix="/auto/subscriptions", tags=["auto-subscriptions"])


@router.get("", response_model=dict[str, Any])
async def list_subscriptions(
    status_filter: str | None = Query(None, alias="status"),
    category: str | None = Query(None),
    conn: AsyncConnection = Depends(get_tenant_conn),
    org_id: int = Depends(get_current_org),
    _auth: dict = Depends(require_permission("subscriptions:read")),
) -> dict[str, Any]:
    """Liste tous les abonnements."""
    subs = await subscription_service.list_subscriptions(
        conn, org_id, status_filter=status_filter, category_filter=category
    )
    return api_response(subs)


@router.get("/stats", response_model=dict[str, Any])
async def get_stats(
    conn: AsyncConnection = Depends(get_tenant_conn),
    org_id: int = Depends(get_current_org),
    _auth: dict = Depends(require_permission("subscriptions:read")),
) -> dict[str, Any]:
    """Statistiques des abonnements."""
    stats = await subscription_service.get_stats(conn, org_id)
    return api_response(stats)


@router.post("", response_model=dict[str, Any], status_code=status.HTTP_201_CREATED)
async def create_subscription(
    data: dict[str, Any],
    conn: AsyncConnection = Depends(get_tenant_conn),
    org_id: int = Depends(get_current_org),
    _auth: dict = Depends(require_permission("subscriptions:write")),
) -> dict[str, Any]:
    """Crée un nouvel abonnement."""
    sub = await subscription_service.create_subscription(conn, org_id, data)
    return api_response(sub)


@router.patch("/{sub_id}", response_model=dict[str, Any])
async def update_subscription(
    sub_id: int,
    data: dict[str, Any],
    conn: AsyncConnection = Depends(get_tenant_conn),
    org_id: int = Depends(get_current_org),
    _auth: dict = Depends(require_permission("subscriptions:write")),
) -> dict[str, Any]:
    """Met à jour un abonnement."""
    sub = await subscription_service.update_subscription(conn, org_id, sub_id, data)
    if not sub:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Abonnement introuvable")
    return api_response(sub)


@router.delete("/{sub_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_subscription(
    sub_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
    org_id: int = Depends(get_current_org),
    _auth: dict = Depends(require_permission("subscriptions:write")),
) -> None:
    """Supprime un abonnement."""
    deleted = await subscription_service.delete_subscription(conn, org_id, sub_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Abonnement introuvable")
