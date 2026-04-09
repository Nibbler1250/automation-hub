"""Automation variables API — CRUD key-value par automation (Railway-style) + global variables."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncConnection

from app.api.deps import get_tenant_conn, require_permission
from app.core.response import api_response
from app.services import variable_service

router = APIRouter(tags=["auto-variables"])

# ---------------------------------------------------------------------------
# Global variables (organization-level, automation_id = NULL)
# ---------------------------------------------------------------------------

global_prefix = "/auto/variables"


@router.get(global_prefix, response_model=dict[str, Any])
async def list_global_variables(
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> dict[str, Any]:
    """Liste les variables globales (secrets masques)."""
    variables = await variable_service.get_global_variables(conn)
    return api_response(variables)


@router.post(
    global_prefix,
    response_model=dict[str, Any],
    status_code=status.HTTP_201_CREATED,
)
async def create_global_variable(
    data: "VariableCreate",
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("automations:write")),
) -> dict[str, Any]:
    """Cree une variable globale."""
    try:
        variable = await variable_service.create_variable(conn, {
            "automation_id": None,
            **data.model_dump(),
        })
        return api_response(variable)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.patch(global_prefix + "/{var_id}", response_model=dict[str, Any])
async def update_global_variable(
    var_id: int,
    data: "VariableUpdate",
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("automations:write")),
) -> dict[str, Any]:
    """Met a jour une variable globale."""
    try:
        updated = await variable_service.update_variable(
            conn, var_id, data.model_dump(exclude_unset=True)
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Variable introuvable",
        )
    return api_response(updated)


@router.delete(
    global_prefix + "/{var_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_global_variable(
    var_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("automations:write")),
) -> None:
    """Supprime une variable globale."""
    deleted = await variable_service.delete_variable(conn, var_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Variable introuvable",
        )


@router.get(global_prefix + "/{var_id}/reveal", response_model=dict[str, Any])
async def reveal_global_variable(
    var_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("admin")),
) -> dict[str, Any]:
    """Revele la valeur dechiffree d'un secret global (admin only)."""
    variable = await variable_service.reveal_variable(conn, var_id)
    if not variable:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Variable introuvable",
        )
    return api_response(variable)


@router.post(global_prefix + "/bulk", response_model=dict[str, Any])
async def bulk_import_global(
    data: "BulkImport",
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("automations:write")),
) -> dict[str, Any]:
    """Import bulk de variables globales depuis du texte format .env."""
    try:
        entries = variable_service.parse_env_text(data.text)
        if not entries:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Aucune variable trouvee dans le texte",
            )
        variables = await variable_service.bulk_upsert_variables(
            conn, None, entries
        )
        return api_response(variables)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


# ---------------------------------------------------------------------------
# Per-automation variables
# ---------------------------------------------------------------------------

auto_prefix = "/auto/automations/{automation_id}/variables"


class VariableCreate(BaseModel):
    key: str
    value: str = ""
    is_secret: bool = False
    description: str | None = None


class VariableUpdate(BaseModel):
    key: str | None = None
    value: str | None = None
    is_secret: bool | None = None
    description: str | None = None


class BulkImport(BaseModel):
    text: str


@router.get(auto_prefix, response_model=dict[str, Any])
async def list_variables(
    automation_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> dict[str, Any]:
    """Liste les variables d'une automation (secrets masques)."""
    variables = await variable_service.get_variables(conn, automation_id)
    return api_response(variables)


@router.post(
    auto_prefix,
    response_model=dict[str, Any],
    status_code=status.HTTP_201_CREATED,
)
async def create_variable(
    automation_id: int,
    data: VariableCreate,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("automations:write")),
) -> dict[str, Any]:
    """Cree une variable pour une automation."""
    try:
        variable = await variable_service.create_variable(conn, {
            "automation_id": automation_id,
            **data.model_dump(),
        })
        return api_response(variable)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.patch(auto_prefix + "/{var_id}", response_model=dict[str, Any])
async def update_variable(
    automation_id: int,
    var_id: int,
    data: VariableUpdate,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("automations:write")),
) -> dict[str, Any]:
    """Met a jour une variable."""
    try:
        updated = await variable_service.update_variable(
            conn, var_id, data.model_dump(exclude_unset=True)
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Variable introuvable",
        )
    return api_response(updated)


@router.delete(
    auto_prefix + "/{var_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_variable(
    automation_id: int,
    var_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("automations:write")),
) -> None:
    """Supprime une variable."""
    deleted = await variable_service.delete_variable(conn, var_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Variable introuvable",
        )


@router.post(auto_prefix + "/bulk", response_model=dict[str, Any])
async def bulk_import(
    automation_id: int,
    data: BulkImport,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("automations:write")),
) -> dict[str, Any]:
    """Import bulk de variables depuis du texte format .env."""
    try:
        entries = variable_service.parse_env_text(data.text)
        if not entries:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Aucune variable trouvee dans le texte",
            )
        variables = await variable_service.bulk_upsert_variables(
            conn, automation_id, entries
        )
        return api_response(variables)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.get(auto_prefix + "/{var_id}/reveal", response_model=dict[str, Any])
async def reveal_variable(
    automation_id: int,
    var_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("admin")),
) -> dict[str, Any]:
    """Revele la valeur dechiffree d'un secret (admin only, audit logged)."""
    variable = await variable_service.reveal_variable(conn, var_id)
    if not variable:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Variable introuvable",
        )
    return api_response(variable)
