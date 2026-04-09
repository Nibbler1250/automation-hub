"""Endpoints de consultation des logs d'audit."""

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncConnection

from app.api.deps import get_conn, get_current_org, require_role
from app.core.response import api_response
from app.services import audit_service

router = APIRouter(prefix="/auto/audit", tags=["auto-audit"])


@router.get("", response_model=dict[str, Any])
async def list_audit_logs(
    conn: AsyncConnection = Depends(get_conn),
    org_id: int = Depends(get_current_org),
    _auth: dict = Depends(require_role("admin", "operator")),
    user_id: int | None = Query(None),
    resource_type: str | None = Query(None),
    action: str | None = Query(None),
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
) -> dict[str, Any]:
    """Liste les logs d'audit avec filtres (admin/operator)."""
    # Parser les dates si fournies
    df = (
        datetime.fromisoformat(date_from)
        if date_from
        else None
    )
    dt = (
        datetime.fromisoformat(date_to)
        if date_to
        else None
    )

    logs = await audit_service.get_audit_logs(
        conn=conn,
        org_id=org_id,
        user_id=user_id,
        resource_type=resource_type,
        action=action,
        date_from=df,
        date_to=dt,
        skip=skip,
        limit=limit,
    )
    return api_response(logs, count=len(logs))
