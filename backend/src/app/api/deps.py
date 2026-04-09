"""Dépendances FastAPI partagées entre tous les routers."""

from collections.abc import AsyncGenerator
from typing import Any

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncConnection

from app.core.permissions import has_permission
from app.core.security import decode_token
from app.db.database import get_connection
from app.db.tenant import TenantConnection
from app.services import org_service, user_service

# ID org par défaut pour le mode dev (pas de JWT)
DEFAULT_ORG_ID = 1


async def get_conn() -> AsyncGenerator[AsyncConnection, None]:
    """Dependency pour obtenir une connexion DB brute."""
    async with get_connection() as conn:
        yield conn


async def get_current_user(
    request: Request,
    conn: AsyncConnection = Depends(get_conn),
) -> dict[str, Any]:
    """Extrait l'utilisateur depuis le JWT (cookie ou header).

    Fallback : retourne un user admin fictif si pas de JWT (mode dev).
    """
    token = _extract_token(request)
    if not token:
        # Fallback dev uniquement — en production, rejeter
        from app.core.config import get_settings
        if get_settings().environment == "development":
            return {
                "id": DEFAULT_ORG_ID,
                "username": "admin",
                "org_id": DEFAULT_ORG_ID,
            }
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Non authentifié",
        )

    payload = decode_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token invalide ou expiré",
        )

    user_id_raw = payload.get("sub")
    if not user_id_raw:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token malformé",
        )
    user_id = int(user_id_raw)

    user = await user_service.get_user_by_id(conn, user_id)
    if not user or not user.get("is_active"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Utilisateur introuvable ou inactif",
        )

    # Injecter org_id depuis le token
    user["org_id"] = payload.get("org_id", DEFAULT_ORG_ID)
    return user


async def get_current_org(
    request: Request,
    user: dict[str, Any] = Depends(get_current_user),
    conn: AsyncConnection = Depends(get_conn),
) -> int:
    """Détermine l'org_id actuelle depuis le header ou le JWT."""
    # Header X-Organization-Id prioritaire
    org_header = request.headers.get("X-Organization-Id")
    if org_header:
        try:
            org_id = int(org_header)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="X-Organization-Id invalide",
            )
        # Vérifier que le user appartient à cette org
        membership = await org_service.get_membership(
            conn, user["id"], org_id
        )
        if not membership:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Pas membre de cette organisation",
            )
        return org_id

    # Sinon, org_id du JWT
    return user.get("org_id", DEFAULT_ORG_ID)


async def get_tenant_conn(
    conn: AsyncConnection = Depends(get_conn),
    org_id: int = Depends(get_current_org),
) -> TenantConnection:
    """Retourne une connexion scopée par organisation."""
    return TenantConnection(conn, org_id)


def require_role(*roles: str):
    """Dependency factory — vérifie que le user a un des rôles listés."""
    async def checker(
        user: dict = Depends(get_current_user),
        org_id: int = Depends(get_current_org),
        conn: AsyncConnection = Depends(get_conn),
    ) -> dict:
        membership = await org_service.get_membership(
            conn, user["id"], org_id
        )
        if not membership or membership["role"] not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Rôle insuffisant",
            )
        return {**user, "role": membership["role"]}
    return checker


def require_permission(permission: str):
    """Dependency factory — vérifie une permission spécifique."""
    async def checker(
        user: dict = Depends(get_current_user),
        org_id: int = Depends(get_current_org),
        conn: AsyncConnection = Depends(get_conn),
    ) -> dict:
        membership = await org_service.get_membership(
            conn, user["id"], org_id
        )
        if not membership:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Pas membre de cette organisation",
            )
        if not has_permission(membership["role"], permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission manquante: {permission}",
            )
        return {**user, "role": membership["role"]}
    return checker


def _extract_token(request: Request) -> str | None:
    """Extrait le JWT du cookie ou du header Authorization."""
    # Cookie httpOnly
    token = request.cookies.get("autohub_token")
    if token:
        return token

    # Header Authorization: Bearer xxx
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        return auth_header[7:]

    return None
