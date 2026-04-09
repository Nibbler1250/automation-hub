"""Service organisation pour gestion multi-tenant."""

from typing import Any

from sqlalchemy import delete, insert, select, update
from sqlalchemy.ext.asyncio import AsyncConnection

from app.models.organizations import organization_members, organizations


async def get_org(
    conn: AsyncConnection, org_id: int
) -> dict[str, Any] | None:
    """Récupère une organisation par ID."""
    result = await conn.execute(
        select(organizations).where(organizations.c.id == org_id)
    )
    row = result.fetchone()
    return dict(row._mapping) if row else None


async def get_org_by_slug(
    conn: AsyncConnection, slug: str
) -> dict[str, Any] | None:
    """Récupère une organisation par slug."""
    result = await conn.execute(
        select(organizations).where(organizations.c.slug == slug)
    )
    row = result.fetchone()
    return dict(row._mapping) if row else None


async def create_org(
    conn: AsyncConnection, data: dict[str, Any]
) -> dict[str, Any]:
    """Crée une nouvelle organisation."""
    result = await conn.execute(
        insert(organizations).values(**data).returning(organizations)
    )
    await conn.commit()
    row = result.fetchone()
    return dict(row._mapping) if row else {}


async def get_org_members(
    conn: AsyncConnection, org_id: int
) -> list[dict[str, Any]]:
    """Liste les membres d'une organisation."""
    from app.models.users import users

    result = await conn.execute(
        select(
            organization_members.c.id,
            organization_members.c.user_id,
            organization_members.c.role,
            users.c.username,
            users.c.email,
            users.c.display_name,
            users.c.is_active,
        )
        .select_from(
            organization_members.join(
                users, organization_members.c.user_id == users.c.id
            )
        )
        .where(organization_members.c.organization_id == org_id)
    )
    return [dict(row._mapping) for row in result.fetchall()]


async def get_membership(
    conn: AsyncConnection, user_id: int, org_id: int
) -> dict[str, Any] | None:
    """Récupère le membership d'un user dans une org."""
    result = await conn.execute(
        select(organization_members).where(
            organization_members.c.user_id == user_id,
            organization_members.c.organization_id == org_id,
        )
    )
    row = result.fetchone()
    return dict(row._mapping) if row else None


async def add_member(
    conn: AsyncConnection,
    org_id: int,
    user_id: int,
    role: str = "viewer",
) -> dict[str, Any]:
    """Ajoute un membre à une organisation."""
    result = await conn.execute(
        insert(organization_members)
        .values(
            organization_id=org_id,
            user_id=user_id,
            role=role,
        )
        .returning(organization_members)
    )
    await conn.commit()
    row = result.fetchone()
    return dict(row._mapping) if row else {}


async def update_member_role(
    conn: AsyncConnection,
    org_id: int,
    user_id: int,
    role: str,
) -> dict[str, Any] | None:
    """Change le rôle d'un membre."""
    result = await conn.execute(
        update(organization_members)
        .where(
            organization_members.c.organization_id == org_id,
            organization_members.c.user_id == user_id,
        )
        .values(role=role)
        .returning(organization_members)
    )
    await conn.commit()
    row = result.fetchone()
    return dict(row._mapping) if row else None


async def remove_member(
    conn: AsyncConnection, org_id: int, user_id: int
) -> bool:
    """Retire un membre d'une organisation."""
    result = await conn.execute(
        delete(organization_members).where(
            organization_members.c.organization_id == org_id,
            organization_members.c.user_id == user_id,
        )
    )
    await conn.commit()
    return result.rowcount > 0


async def get_user_default_org(
    conn: AsyncConnection, user_id: int
) -> dict[str, Any] | None:
    """Récupère l'org par défaut d'un user (première org)."""
    result = await conn.execute(
        select(
            organizations.c.id,
            organizations.c.name,
            organizations.c.slug,
            organization_members.c.role,
        )
        .select_from(
            organization_members.join(
                organizations,
                organization_members.c.organization_id
                == organizations.c.id,
            )
        )
        .where(organization_members.c.user_id == user_id)
        .limit(1)
    )
    row = result.fetchone()
    return dict(row._mapping) if row else None


async def get_user_orgs(
    conn: AsyncConnection, user_id: int
) -> list[dict[str, Any]]:
    """Liste toutes les orgs d'un user."""
    result = await conn.execute(
        select(
            organizations.c.id,
            organizations.c.name,
            organizations.c.slug,
            organization_members.c.role,
        )
        .select_from(
            organization_members.join(
                organizations,
                organization_members.c.organization_id
                == organizations.c.id,
            )
        )
        .where(organization_members.c.user_id == user_id)
    )
    return [dict(row._mapping) for row in result.fetchall()]
