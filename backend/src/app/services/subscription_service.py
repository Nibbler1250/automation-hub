"""Service CRUD pour la gestion des abonnements."""

from typing import Any

from sqlalchemy import delete, insert, select, update

from app.models.subscriptions import subscriptions


async def list_subscriptions(
    conn: Any,
    org_id: int,
    status_filter: str | None = None,
    category_filter: str | None = None,
) -> list[dict]:
    """Liste les abonnements avec filtres optionnels."""
    q = select(subscriptions).where(subscriptions.c.organization_id == org_id)
    if status_filter:
        q = q.where(subscriptions.c.status == status_filter)
    if category_filter:
        q = q.where(subscriptions.c.category == category_filter)
    q = q.order_by(subscriptions.c.name)
    result = await conn.execute(q)
    return [dict(r._mapping) for r in result]


async def get_subscription(conn: Any, org_id: int, sub_id: int) -> dict | None:
    """Récupère un abonnement par ID."""
    q = select(subscriptions).where(
        subscriptions.c.id == sub_id,
        subscriptions.c.organization_id == org_id,
    )
    result = await conn.execute(q)
    row = result.first()
    return dict(row._mapping) if row else None


async def create_subscription(conn: Any, org_id: int, data: dict) -> dict:
    """Crée un nouvel abonnement."""
    data["organization_id"] = org_id
    result = await conn.execute(insert(subscriptions).values(**data))
    await conn.commit()
    return await get_subscription(conn, org_id, result.lastrowid) or data


async def update_subscription(conn: Any, org_id: int, sub_id: int, data: dict) -> dict | None:
    """Met à jour un abonnement."""
    data.pop("id", None)
    data.pop("organization_id", None)
    await conn.execute(
        update(subscriptions)
        .where(subscriptions.c.id == sub_id, subscriptions.c.organization_id == org_id)
        .values(**data)
    )
    await conn.commit()
    return await get_subscription(conn, org_id, sub_id)


async def delete_subscription(conn: Any, org_id: int, sub_id: int) -> bool:
    """Supprime un abonnement."""
    result = await conn.execute(
        delete(subscriptions).where(
            subscriptions.c.id == sub_id,
            subscriptions.c.organization_id == org_id,
        )
    )
    await conn.commit()
    return result.rowcount > 0


async def get_stats(conn: Any, org_id: int) -> dict:
    """Calcule les statistiques des abonnements."""
    subs = await list_subscriptions(conn, org_id)
    active = [s for s in subs if s["status"] == "active"]

    monthly_cost = 0.0
    for s in active:
        amount = s["amount"] or 0
        cycle = s.get("billing_cycle", "monthly")
        if cycle == "yearly":
            monthly_cost += amount / 12
        elif cycle == "quarterly":
            monthly_cost += amount / 3
        elif cycle == "weekly":
            monthly_cost += amount * 4.33
        else:
            monthly_cost += amount

    # Répartition par catégorie
    by_category: dict[str, float] = {}
    for s in active:
        cat = s.get("category", "other")
        amount = s["amount"] or 0
        cycle = s.get("billing_cycle", "monthly")
        if cycle == "yearly":
            equiv = amount / 12
        elif cycle == "quarterly":
            equiv = amount / 3
        elif cycle == "weekly":
            equiv = amount * 4.33
        else:
            equiv = amount
        by_category[cat] = by_category.get(cat, 0) + equiv

    return {
        "total_count": len(subs),
        "active_count": len(active),
        "monthly_cost": round(monthly_cost, 2),
        "yearly_cost": round(monthly_cost * 12, 2),
        "by_category": by_category,
    }
