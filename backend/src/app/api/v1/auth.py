"""Endpoints d'authentification — login, logout, me."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.ext.asyncio import AsyncConnection

from app.api.deps import get_conn, get_current_org, get_current_user, require_role
from app.core.response import api_response
from app.core.security import create_access_token
from app.schemas.auth import LoginRequest, RegisterRequest
from app.services import org_service, user_service

router = APIRouter(prefix="/auth", tags=["auth"])

# Cookie config — distinct name to avoid clashing with other apps on the same domain
COOKIE_NAME = "autohub_token"
COOKIE_MAX_AGE = 7 * 24 * 60 * 60  # 7 days (local tool)
COOKIE_PATH = "/"


@router.post("/login", response_model=dict[str, Any])
async def login(
    data: LoginRequest,
    response: Response,
    conn: AsyncConnection = Depends(get_conn),
) -> dict[str, Any]:
    """Authentifie un utilisateur, retourne JWT dans cookie httpOnly."""
    user = await user_service.authenticate_user(
        conn, data.username, data.password
    )
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Identifiants invalides",
        )

    # Récupérer l'org par défaut
    default_org = await org_service.get_user_default_org(
        conn, user["id"]
    )
    org_id = default_org["id"] if default_org else None

    token = create_access_token(
        {
            "sub": str(user["id"]),
            "username": user["username"],
            "org_id": org_id,
        }
    )

    # Cookie httpOnly sécurisé
    from app.core.config import get_settings
    _settings = get_settings()
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        max_age=COOKIE_MAX_AGE,
        path=COOKIE_PATH,
        httponly=True,
        samesite="lax",
        secure=_settings.environment != "development",
    )

    return api_response(
        {
            "user": {
                "id": user["id"],
                "username": user["username"],
                "display_name": user.get("display_name"),
            },
            "org_id": org_id,
        }
    )


@router.post("/logout")
async def logout(response: Response) -> dict[str, Any]:
    """Déconnecte l'utilisateur en effaçant le cookie."""
    response.delete_cookie(
        key=COOKIE_NAME,
        path=COOKIE_PATH,
    )
    return api_response({"message": "Déconnecté"})


@router.get("/me", response_model=dict[str, Any])
async def get_me(
    conn: AsyncConnection = Depends(get_conn),
    user: dict = Depends(get_current_user),
) -> dict[str, Any]:
    """Retourne le profil de l'utilisateur connecté + ses orgs."""
    orgs = await org_service.get_user_orgs(conn, user["id"])
    return api_response(
        {
            "user": {
                "id": user["id"],
                "username": user["username"],
                "display_name": user.get("display_name"),
                "email": user.get("email"),
            },
            "organizations": orgs,
            "current_org_id": user.get("org_id"),
        }
    )


@router.post(
    "/register",
    response_model=dict[str, Any],
    status_code=status.HTTP_201_CREATED,
)
async def register(
    data: RegisterRequest,
    conn: AsyncConnection = Depends(get_conn),
    _auth: dict = Depends(require_role("admin")),
) -> dict[str, Any]:
    """Crée un nouveau compte utilisateur (admin seulement)."""
    # Vérifier unicité
    existing = await user_service.get_user_by_username(
        conn, data.username
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ce nom d'utilisateur existe déjà",
        )

    user = await user_service.create_user(conn, data.model_dump())

    # Ajouter à l'org par défaut
    default_org = await org_service.get_org_by_slug(conn, "default")
    if default_org:
        await org_service.add_member(
            conn, default_org["id"], user["id"], "viewer"
        )

    return api_response(
        {
            "id": user["id"],
            "username": user["username"],
            "email": user["email"],
        }
    )


# --- Gestion des membres (admin only) ---


@router.get("/org/members", response_model=dict[str, Any])
async def list_members(
    conn: AsyncConnection = Depends(get_conn),
    org_id: int = Depends(get_current_org),
    _auth: dict = Depends(require_role("admin")),
) -> dict[str, Any]:
    """Liste les membres de l'organisation courante."""
    members = await org_service.get_org_members(conn, org_id)
    return api_response(members)


@router.post(
    "/org/members",
    response_model=dict[str, Any],
    status_code=status.HTTP_201_CREATED,
)
async def add_member(
    data: dict[str, Any],
    conn: AsyncConnection = Depends(get_conn),
    org_id: int = Depends(get_current_org),
    _auth: dict = Depends(require_role("admin")),
) -> dict[str, Any]:
    """Ajoute un membre à l'organisation."""
    user = await user_service.get_user_by_username(
        conn, data.get("username", "")
    )
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Utilisateur introuvable",
        )
    member = await org_service.add_member(
        conn, org_id, user["id"], data.get("role", "viewer")
    )
    return api_response(member)


@router.patch(
    "/org/members/{user_id}",
    response_model=dict[str, Any],
)
async def update_member_role(
    user_id: int,
    data: dict[str, Any],
    conn: AsyncConnection = Depends(get_conn),
    org_id: int = Depends(get_current_org),
    _auth: dict = Depends(require_role("admin")),
) -> dict[str, Any]:
    """Change le rôle d'un membre."""
    role = data.get("role")
    if role not in ("admin", "operator", "viewer"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Rôle invalide (admin/operator/viewer)",
        )
    updated = await org_service.update_member_role(
        conn, org_id, user_id, role
    )
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Membre introuvable",
        )
    return api_response(updated)


@router.delete(
    "/org/members/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_member(
    user_id: int,
    conn: AsyncConnection = Depends(get_conn),
    org_id: int = Depends(get_current_org),
    _auth: dict = Depends(require_role("admin")),
) -> None:
    """Retire un membre de l'organisation."""
    removed = await org_service.remove_member(conn, org_id, user_id)
    if not removed:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Membre introuvable",
        )
