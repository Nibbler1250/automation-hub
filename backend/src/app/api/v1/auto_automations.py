"""Automation Hub - Automation workflow management API endpoints."""

import secrets
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncConnection

from app.api.deps import get_tenant_conn, require_permission
from app.core.response import api_response
from app.db.database import get_connection
from app.models.auto_automations import auto_automations
from app.services import automation_service, template_service, variable_service

router = APIRouter(prefix="/auto/automations", tags=["auto-automations"])


class AutomationCreate(BaseModel):
    """Schema for creating an automation."""

    name: str
    project_id: int | None = None
    automation_type: str = "custom"  # email_check, email_parse, feed_digest, condition_action, custom
    schedule: str | None = None  # cron expression
    config: dict[str, Any] = {}
    ai_config: dict[str, Any] | None = None
    action_config: dict[str, Any] = {}


class AutomationUpdate(BaseModel):
    """Schema for updating an automation."""

    name: str | None = None
    project_id: int | None = None
    automation_type: str | None = None
    schedule: str | None = None
    config: dict[str, Any] | None = None
    ai_config: dict[str, Any] | None = None
    action_config: dict[str, Any] | None = None
    is_active: bool | None = None


class AutomationImport(BaseModel):
    """Schema for importing an automation from JSON."""

    name: str
    automation_type: str = "custom"
    schedule: str | None = None
    config: dict[str, Any] = {}
    ai_config: dict[str, Any] | None = None
    action_config: dict[str, Any] = {}
    variables: list[dict[str, Any]] = []


@router.get("", response_model=dict[str, Any])
async def list_automations(
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> dict[str, Any]:
    """List all automations."""
    automations = await automation_service.get_automations(conn)
    return api_response(automations)


# --- Templates (AVANT les routes /{automation_id}) ---


@router.get("/templates", response_model=dict[str, Any])
async def list_templates(
    category: str | None = None,
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> dict[str, Any]:
    """Liste les templates d'automations disponibles."""
    templates = await template_service.get_templates(conn, category)
    return api_response(templates)


@router.get("/templates/{template_id}", response_model=dict[str, Any])
async def get_template(
    template_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> dict[str, Any]:
    """Détail d'un template."""
    template = await template_service.get_template(conn, template_id)
    if not template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Template introuvable",
        )
    return api_response(template)


@router.post(
    "/from-template/{template_id}",
    response_model=dict[str, Any],
    status_code=status.HTTP_201_CREATED,
)
async def create_from_template(
    template_id: int,
    overrides: dict[str, Any] | None = None,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("automations:write")),
) -> dict[str, Any]:
    """Crée une automation à partir d'un template."""
    try:
        automation = await template_service.create_from_template(
            conn, template_id, overrides or {}
        )
        return api_response(automation)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )


@router.post(
    "/import",
    response_model=dict[str, Any],
    status_code=status.HTTP_201_CREATED,
)
async def import_automation(
    data: AutomationImport,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("automations:write")),
) -> dict[str, Any]:
    """Import an automation from a JSON export (with optional variables)."""
    automation = await automation_service.create_automation(conn, {
        "name": data.name,
        "automation_type": data.automation_type,
        "schedule": data.schedule,
        "config": data.config,
        "ai_config": data.ai_config,
        "action_config": data.action_config,
    })
    new_id = automation["id"]

    # Import variables (skip secret values — they must be re-entered)
    for var in data.variables:
        await variable_service.create_variable(conn, {
            "automation_id": new_id,
            "key": var.get("key", ""),
            "value": var.get("value", ""),
            "is_secret": var.get("is_secret", False),
            "description": var.get("description"),
        })

    return api_response(automation)


# ---------------------------------------------------------------------------
# Public webhook trigger (no auth — MUST be before /{automation_id} routes)
# ---------------------------------------------------------------------------


@router.post("/webhook/{token}", response_model=dict[str, Any])
async def trigger_webhook(
    token: str,
    request: Request,
) -> dict[str, Any]:
    """Public endpoint: trigger an automation via webhook token."""
    async with get_connection() as conn:
        result = await conn.execute(
            select(auto_automations).where(
                auto_automations.c.webhook_token == token
            )
        )
        row = result.fetchone()

    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invalid webhook token",
        )

    automation = dict(row._mapping)

    if not automation.get("is_active"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Automation is disabled",
        )

    # Parse JSON fields for the engine
    automation_service._parse_json_fields(automation)

    import asyncio

    from app.services.automation_engine import get_automation_engine

    engine = get_automation_engine()
    asyncio.create_task(engine._run_automation(automation))

    return api_response({
        "triggered": True,
        "automation_id": automation["id"],
    })


@router.get("/{automation_id}", response_model=dict[str, Any])
async def get_automation(
    automation_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> dict[str, Any]:
    """Get an automation by ID."""
    automation = await automation_service.get_automation(conn, automation_id)
    if not automation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Automation not found",
        )
    return api_response(automation)


@router.post("", response_model=dict[str, Any], status_code=status.HTTP_201_CREATED)
async def create_automation(
    data: AutomationCreate,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("automations:write")),
) -> dict[str, Any]:
    """Create a new automation."""
    automation = await automation_service.create_automation(conn, data.model_dump())
    return api_response(automation)


@router.patch("/{automation_id}", response_model=dict[str, Any])
async def update_automation(
    automation_id: int,
    data: AutomationUpdate,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("automations:write")),
) -> dict[str, Any]:
    """Update an automation."""
    updated = await automation_service.update_automation(
        conn, automation_id, data.model_dump(exclude_unset=True)
    )
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Automation not found",
        )
    return api_response(updated)


@router.delete("/{automation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_automation(
    automation_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("automations:write")),
) -> None:
    """Delete an automation."""
    deleted = await automation_service.delete_automation(conn, automation_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Automation not found",
        )


@router.post("/{automation_id}/run", response_model=dict[str, Any])
async def run_automation(
    automation_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("automations:execute")),
) -> dict[str, Any]:
    """Manually run an automation."""
    automation = await automation_service.get_automation(conn, automation_id)
    if not automation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Automation not found",
        )

    if not automation.get("is_active"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Automation is disabled",
        )

    # Run the automation for real via the engine
    import asyncio

    from app.services.automation_engine import get_automation_engine

    engine = get_automation_engine()
    asyncio.create_task(engine._run_automation(automation))

    return api_response({"triggered": True, "automation_id": automation_id})


@router.post("/{automation_id}/enable", response_model=dict[str, Any])
async def enable_automation(
    automation_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("automations:write")),
) -> dict[str, Any]:
    """Enable an automation."""
    result = await automation_service.update_automation(
        conn, automation_id, {"is_active": True}
    )
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Automation not found",
        )
    return api_response(result)


@router.post("/{automation_id}/disable", response_model=dict[str, Any])
async def disable_automation(
    automation_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("automations:write")),
) -> dict[str, Any]:
    """Disable an automation."""
    result = await automation_service.update_automation(
        conn, automation_id, {"is_active": False}
    )
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Automation not found",
        )
    return api_response(result)


@router.get("/{automation_id}/results", response_model=dict[str, Any])
async def get_automation_results(
    automation_id: int,
    skip: int = 0,
    limit: int = 50,
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> dict[str, Any]:
    """Get execution results for an automation."""
    automation = await automation_service.get_automation(conn, automation_id)
    if not automation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Automation not found",
        )

    results = await automation_service.get_automation_results(
        conn, automation_id, skip=skip, limit=limit
    )
    return api_response(results)


@router.post(
    "/{automation_id}/duplicate",
    response_model=dict[str, Any],
    status_code=status.HTTP_201_CREATED,
)
async def duplicate_automation(
    automation_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("automations:write")),
) -> dict[str, Any]:
    """Duplicate an automation (with its variables)."""
    original = await automation_service.get_automation(conn, automation_id)
    if not original:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Automation not found",
        )

    # Create the copy
    new_auto = await automation_service.create_automation(conn, {
        "name": original["name"] + " (copy)",
        "project_id": original.get("project_id"),
        "automation_type": original.get("automation_type", "custom"),
        "schedule": original.get("schedule"),
        "config": original.get("config", {}),
        "ai_config": original.get("ai_config"),
        "action_config": original.get("action_config", {}),
    })
    new_id = new_auto["id"]

    # Copy variables (with raw/decrypted values)
    raw_vars = await variable_service.get_raw_variables(conn, automation_id)
    for var in raw_vars:
        await variable_service.create_variable(conn, {
            "automation_id": new_id,
            "key": var["key"],
            "value": var.get("value", ""),
            "is_secret": var.get("is_secret", False),
            "description": var.get("description"),
        })

    return api_response(new_auto)


@router.get("/{automation_id}/export", response_model=dict[str, Any])
async def export_automation(
    automation_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> dict[str, Any]:
    """Export an automation as JSON (secret values masked)."""
    automation = await automation_service.get_automation(conn, automation_id)
    if not automation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Automation not found",
        )

    # Get variables with secrets masked
    variables = await variable_service.get_variables(conn, automation_id)

    export_data = {
        "name": automation["name"],
        "automation_type": automation.get("automation_type", "custom"),
        "schedule": automation.get("schedule"),
        "config": automation.get("config", {}),
        "ai_config": automation.get("ai_config"),
        "action_config": automation.get("action_config", {}),
        "variables": [
            {
                "key": v["key"],
                "value": v["value"],  # already masked for secrets
                "is_secret": v.get("is_secret", False),
                "description": v.get("description"),
            }
            for v in variables
        ],
    }
    return api_response(export_data)


# ---------------------------------------------------------------------------
# Webhook token management
# ---------------------------------------------------------------------------


@router.post(
    "/{automation_id}/webhook-token",
    response_model=dict[str, Any],
)
async def generate_webhook_token(
    automation_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("automations:write")),
) -> dict[str, Any]:
    """Generate (or regenerate) a webhook token for an automation."""
    automation = await automation_service.get_automation(
        conn, automation_id
    )
    if not automation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Automation not found",
        )

    token = secrets.token_urlsafe(32)
    result = await conn.execute(
        update(auto_automations)
        .where(auto_automations.c.id == automation_id)
        .values(webhook_token=token)
        .returning(auto_automations)
    )
    await conn.commit()
    row = result.fetchone()
    if not row:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate token",
        )
    return api_response({"webhook_token": token})


@router.delete(
    "/{automation_id}/webhook-token",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_webhook_token(
    automation_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("automations:write")),
) -> None:
    """Remove the webhook token from an automation."""
    await conn.execute(
        update(auto_automations)
        .where(auto_automations.c.id == automation_id)
        .values(webhook_token=None)
    )
    await conn.commit()

