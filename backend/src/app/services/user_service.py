"""Service utilisateur pour authentification et CRUD."""

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import insert, select, update
from sqlalchemy.ext.asyncio import AsyncConnection

from app.core.security import hash_password, verify_password
from app.models.users import users

# Champs exclus des réponses API
_SENSITIVE_FIELDS = {"password_hash"}


def _sanitize_user(data: dict[str, Any]) -> dict[str, Any]:
    """Retire les champs sensibles d'un dict utilisateur."""
    return {k: v for k, v in data.items() if k not in _SENSITIVE_FIELDS}


async def get_user_by_id(
    conn: AsyncConnection, user_id: int
) -> dict[str, Any] | None:
    """Récupère un utilisateur par ID."""
    result = await conn.execute(
        select(users).where(users.c.id == user_id)
    )
    row = result.fetchone()
    return _sanitize_user(dict(row._mapping)) if row else None


async def get_user_by_username(
    conn: AsyncConnection, username: str
) -> dict[str, Any] | None:
    """Récupère un utilisateur par username."""
    result = await conn.execute(
        select(users).where(users.c.username == username)
    )
    row = result.fetchone()
    return _sanitize_user(dict(row._mapping)) if row else None


async def _get_user_with_hash(
    conn: AsyncConnection, username: str
) -> dict[str, Any] | None:
    """Récupère un user AVEC password_hash (usage interne auth)."""
    result = await conn.execute(
        select(users).where(users.c.username == username)
    )
    row = result.fetchone()
    return dict(row._mapping) if row else None


async def authenticate_user(
    conn: AsyncConnection, username: str, password: str
) -> dict[str, Any] | None:
    """Authentifie un utilisateur. Retourne le user ou None."""
    user = await _get_user_with_hash(conn, username)
    if not user:
        return None
    if not user.get("is_active"):
        return None
    if not verify_password(password, user["password_hash"]):
        return None
    return _sanitize_user(user)


async def create_user(
    conn: AsyncConnection, data: dict[str, Any]
) -> dict[str, Any]:
    """Crée un nouvel utilisateur."""
    data["password_hash"] = hash_password(data.pop("password"))
    result = await conn.execute(
        insert(users).values(**data).returning(users)
    )
    await conn.commit()
    row = result.fetchone()
    return dict(row._mapping) if row else {}


async def update_user(
    conn: AsyncConnection, user_id: int, data: dict[str, Any]
) -> dict[str, Any] | None:
    """Met à jour un utilisateur."""
    if "password" in data:
        data["password_hash"] = hash_password(data.pop("password"))
    data["updated_at"] = datetime.now(timezone.utc)
    result = await conn.execute(
        update(users)
        .where(users.c.id == user_id)
        .values(**data)
        .returning(users)
    )
    await conn.commit()
    row = result.fetchone()
    return dict(row._mapping) if row else None
