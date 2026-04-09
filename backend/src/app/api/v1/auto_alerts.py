"""Automation Hub - Alert rules and history API endpoints."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncConnection

from app.api.deps import get_tenant_conn, require_permission
from app.core.response import api_response
from app.services import alert_service

router = APIRouter(prefix="/auto/alerts", tags=["auto-alerts"])


class AlertRuleCreate(BaseModel):
    """Schema for creating an alert rule."""

    name: str
    project_id: int | None = None
    condition_type: str  # job_failed, heartbeat_missed, feed_match, custom
    condition_config: dict[str, Any] | None = None
    severity: str = "warning"  # info, warning, error, critical
    notification_channels: list[str] | None = None  # ntfy, email, webhook
    description: str | None = None


class AlertRuleUpdate(BaseModel):
    """Schema for updating an alert rule."""

    name: str | None = None
    condition_type: str | None = None
    condition_config: dict[str, Any] | None = None
    severity: str | None = None
    notification_channels: list[str] | None = None
    is_enabled: bool | None = None
    description: str | None = None


# ============================================================================
# Alert Rules
# ============================================================================


@router.get("/rules", response_model=dict[str, Any])
async def list_alert_rules(
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> dict[str, Any]:
    """List all alert rules."""
    rules = await alert_service.get_alert_rules(conn)
    return api_response(rules)


@router.post("/rules", response_model=dict[str, Any], status_code=status.HTTP_201_CREATED)
async def create_alert_rule(
    data: AlertRuleCreate,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("alerts:write")),
) -> dict[str, Any]:
    """Create a new alert rule."""
    rule = await alert_service.create_alert_rule(conn, data.model_dump())
    return api_response(rule)


@router.patch("/rules/{rule_id}", response_model=dict[str, Any])
async def update_alert_rule(
    rule_id: int,
    data: AlertRuleUpdate,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("alerts:write")),
) -> dict[str, Any]:
    """Update an alert rule."""
    updated = await alert_service.update_alert_rule(
        conn, rule_id, data.model_dump(exclude_unset=True)
    )
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Alert rule not found",
        )
    return api_response(updated)


@router.delete("/rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_alert_rule(
    rule_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> None:
    """Delete an alert rule."""
    deleted = await alert_service.delete_alert_rule(conn, rule_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Alert rule not found",
        )


# ============================================================================
# Alert History
# ============================================================================


@router.get("/history", response_model=dict[str, Any])
async def list_alert_history(
    skip: int = 0,
    limit: int = 50,
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> dict[str, Any]:
    """List alert history with pagination."""
    history = await alert_service.get_alert_history(conn, skip=skip, limit=limit)
    return api_response(history)


@router.post("/history/{alert_id}/ack", response_model=dict[str, Any])
async def acknowledge_alert(
    alert_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("alerts:acknowledge")),
) -> dict[str, Any]:
    """Acknowledge an alert."""
    alert = await alert_service.acknowledge_alert(conn, alert_id)
    if not alert:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Alert not found",
        )
    return api_response(alert)
