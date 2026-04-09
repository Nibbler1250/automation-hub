"""Service pour les templates d'automations."""

import json
from typing import Any

from sqlalchemy import insert, select
from sqlalchemy.ext.asyncio import AsyncConnection

from app.models.automation_templates import automation_templates
from app.models.auto_automations import auto_automations


async def get_templates(
    conn: AsyncConnection,
    category: str | None = None,
) -> list[dict[str, Any]]:
    """Liste les templates, filtrable par catégorie."""
    query = select(automation_templates).order_by(
        automation_templates.c.category,
        automation_templates.c.name,
    )
    if category:
        query = query.where(
            automation_templates.c.category == category
        )
    result = await conn.execute(query)
    rows = []
    for row in result.fetchall():
        d = dict(row._mapping)
        # Parser les champs JSON
        for field in ("default_config", "default_ai_config",
                      "default_action_config", "required_services"):
            if d.get(field):
                try:
                    d[field] = json.loads(d[field])
                except (json.JSONDecodeError, TypeError):
                    pass
        rows.append(d)
    return rows


async def get_template(
    conn: AsyncConnection, template_id: int
) -> dict[str, Any] | None:
    """Récupère un template par ID."""
    result = await conn.execute(
        select(automation_templates).where(
            automation_templates.c.id == template_id
        )
    )
    row = result.fetchone()
    if not row:
        return None
    d = dict(row._mapping)
    for field in ("default_config", "default_ai_config",
                  "default_action_config", "required_services"):
        if d.get(field):
            try:
                d[field] = json.loads(d[field])
            except (json.JSONDecodeError, TypeError):
                pass
    return d


async def create_from_template(
    conn: AsyncConnection,
    template_id: int,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Crée une automation à partir d'un template."""
    template = await get_template(conn, template_id)
    if not template:
        raise ValueError(f"Template {template_id} introuvable")

    overrides = overrides or {}

    # Construire les données de l'automation
    config = template.get("default_config", {})
    if isinstance(config, str):
        config = json.loads(config)
    if "config" in overrides:
        config.update(overrides.pop("config"))

    data = {
        "name": overrides.get("name", template["name"]),
        "automation_type": template["automation_type"],
        "schedule": overrides.get(
            "schedule", template.get("default_schedule")
        ),
        "config": json.dumps(config),
        "ai_config": (
            json.dumps(template["default_ai_config"])
            if template.get("default_ai_config")
            else None
        ),
        "action_config": json.dumps(
            template.get("default_action_config", {})
        ),
        "project_id": overrides.get("project_id"),
    }

    result = await conn.execute(
        insert(auto_automations)
        .values(**data)
        .returning(auto_automations)
    )
    await conn.commit()
    row = result.fetchone()
    return dict(row._mapping) if row else {}
