"""Service audit pour logger et consulter les actions."""

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import desc, insert, select
from sqlalchemy.ext.asyncio import AsyncConnection

from app.models.audit_logs import audit_logs


async def log_action(
    conn: AsyncConnection,
    org_id: int | None,
    user_id: int | None,
    action: str,
    resource_type: str,
    resource_id: int | None = None,
    payload: dict | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> None:
    """Enregistre une action dans l'audit log."""
    # Sanitize : exclure les champs sensibles
    if payload:
        payload = {
            k: v for k, v in payload.items()
            if k not in ("password", "password_hash", "token")
        }

    await conn.execute(
        insert(audit_logs).values(
            organization_id=org_id,
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            payload=json.dumps(payload) if payload else None,
            ip_address=ip_address,
            user_agent=user_agent,
        )
    )
    await conn.commit()


async def get_audit_logs(
    conn: AsyncConnection,
    org_id: int | None = None,
    user_id: int | None = None,
    resource_type: str | None = None,
    action: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    skip: int = 0,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """Récupère les logs d'audit avec filtres."""
    query = select(audit_logs).order_by(
        desc(audit_logs.c.created_at)
    )

    if org_id is not None:
        query = query.where(
            audit_logs.c.organization_id == org_id
        )
    if user_id is not None:
        query = query.where(audit_logs.c.user_id == user_id)
    if resource_type:
        query = query.where(
            audit_logs.c.resource_type == resource_type
        )
    if action:
        query = query.where(audit_logs.c.action == action)
    if date_from:
        query = query.where(
            audit_logs.c.created_at >= date_from
        )
    if date_to:
        query = query.where(audit_logs.c.created_at <= date_to)

    query = query.offset(skip).limit(limit)
    result = await conn.execute(query)
    rows = []
    for row in result.fetchall():
        d = dict(row._mapping)
        # Parser le payload JSON
        if d.get("payload"):
            try:
                d["payload"] = json.loads(d["payload"])
            except (json.JSONDecodeError, TypeError):
                pass
        rows.append(d)
    return rows
