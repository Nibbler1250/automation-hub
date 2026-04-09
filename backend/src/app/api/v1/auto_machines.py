"""Automation Hub - Machine management API endpoints."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncConnection

from app.api.deps import get_tenant_conn, require_permission
from app.core.response import api_response
from app.services import machine_service

router = APIRouter(prefix="/auto/machines", tags=["auto-machines"])


class MachineCreate(BaseModel):
    """Schema for creating a machine."""

    name: str
    hostname: str
    ssh_user: str = "simon"
    ssh_port: int = 22


class MachineUpdate(BaseModel):
    """Schema for updating a machine."""

    name: str | None = None
    hostname: str | None = None
    ssh_user: str | None = None
    ssh_port: int | None = None
    is_active: bool | None = None


@router.get("", response_model=dict[str, Any])
async def list_machines(
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> dict[str, Any]:
    """List all machines."""
    machines = await machine_service.get_machines(conn)
    return api_response(machines)


@router.get("/{machine_id}", response_model=dict[str, Any])
async def get_machine(
    machine_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> dict[str, Any]:
    """Get a machine by ID."""
    machine = await machine_service.get_machine(conn, machine_id)
    if not machine:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Machine not found",
        )
    return api_response(machine)


@router.post("", response_model=dict[str, Any], status_code=status.HTTP_201_CREATED)
async def create_machine(
    data: MachineCreate,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("machines:write")),
) -> dict[str, Any]:
    """Create a new machine."""
    machine = await machine_service.create_machine(conn, data.model_dump())
    return api_response(machine)


@router.patch("/{machine_id}", response_model=dict[str, Any])
async def update_machine(
    machine_id: int,
    data: MachineUpdate,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("machines:write")),
) -> dict[str, Any]:
    """Update a machine."""
    updated = await machine_service.update_machine(
        conn, machine_id, data.model_dump(exclude_unset=True)
    )
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Machine not found",
        )
    return api_response(updated)


@router.delete("/{machine_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_machine(
    machine_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("machines:write")),
) -> None:
    """Delete a machine."""
    deleted = await machine_service.delete_machine(conn, machine_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Machine not found",
        )


@router.post("/{machine_id}/test-ssh", response_model=dict[str, Any])
async def test_ssh(
    machine_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("machines:ssh")),
) -> dict[str, Any]:
    """Test SSH connectivity to a machine."""
    machine = await machine_service.get_machine(conn, machine_id)
    if not machine:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Machine not found",
        )

    result = await machine_service.test_ssh(conn, machine_id)
    return api_response(result)


@router.post("/{machine_id}/scan", response_model=dict[str, Any])
async def scan_machine(
    machine_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("machines:ssh")),
) -> dict[str, Any]:
    """Scan a machine to discover services, crontabs, etc."""
    machine = await machine_service.get_machine(conn, machine_id)
    if not machine:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Machine not found",
        )

    result = await machine_service.scan_machine(conn, machine_id)
    return api_response(result)
