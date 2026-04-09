"""Automation Hub - Job management API endpoints."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncConnection

from app.api.deps import get_tenant_conn, require_permission
from app.core.response import api_response
from app.services import job_service

router = APIRouter(prefix="/auto/jobs", tags=["auto-jobs"])


class JobCreate(BaseModel):
    """Schema for creating a job."""

    name: str
    machine_id: int
    project_id: int | None = None
    job_type: str  # systemd, cron, docker, process
    unit_name: str | None = None
    schedule: str | None = None
    command: str | None = None
    description: str | None = None
    is_managed: bool = False
    healthcheck_url: str | None = None
    expected_interval_minutes: int | None = None


class JobUpdate(BaseModel):
    """Schema for updating a job."""

    name: str | None = None
    project_id: int | None = None
    schedule: str | None = None
    command: str | None = None
    description: str | None = None
    healthcheck_url: str | None = None
    expected_interval_minutes: int | None = None


@router.get("", response_model=dict[str, Any])
async def list_jobs(
    machine_id: int | None = None,
    project_id: int | None = None,
    job_type: str | None = None,
    job_status: str | None = None,
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> dict[str, Any]:
    """List jobs with optional filtering."""
    jobs = await job_service.get_jobs(
        conn,
        machine_id=machine_id,
        project_id=project_id,
        job_type=job_type,
        status=job_status,
    )
    return api_response(jobs)


@router.get("/{job_id}", response_model=dict[str, Any])
async def get_job(
    job_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> dict[str, Any]:
    """Get a job by ID."""
    job = await job_service.get_job(conn, job_id)
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )
    return api_response(job)


@router.post("", response_model=dict[str, Any], status_code=status.HTTP_201_CREATED)
async def create_job(
    data: JobCreate,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("jobs:write")),
) -> dict[str, Any]:
    """Create a new job."""
    job = await job_service.create_job(conn, data.model_dump())
    return api_response(job)


@router.patch("/{job_id}", response_model=dict[str, Any])
async def update_job(
    job_id: int,
    data: JobUpdate,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("jobs:write")),
) -> dict[str, Any]:
    """Update a job."""
    updated = await job_service.update_job(
        conn, job_id, data.model_dump(exclude_unset=True)
    )
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )
    return api_response(updated)


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_job(
    job_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("jobs:write")),
) -> None:
    """Delete a job (only managed jobs can be deleted)."""
    job = await job_service.get_job(conn, job_id)
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )
    if not job.get("is_managed"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only managed jobs can be deleted",
        )
    await job_service.delete_job(conn, job_id)


@router.post("/{job_id}/enable", response_model=dict[str, Any])
async def enable_job(
    job_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("jobs:execute")),
) -> dict[str, Any]:
    """Enable a job."""
    result = await job_service.enable_job(conn, job_id)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )
    return api_response(result)


@router.post("/{job_id}/disable", response_model=dict[str, Any])
async def disable_job(
    job_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("jobs:execute")),
) -> dict[str, Any]:
    """Disable a job."""
    result = await job_service.disable_job(conn, job_id)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )
    return api_response(result)


@router.post("/{job_id}/run", response_model=dict[str, Any])
async def run_job(
    job_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("jobs:execute")),
) -> dict[str, Any]:
    """Manually run a job."""
    job = await job_service.get_job(conn, job_id)
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )

    try:
        result = await job_service.run_job(conn, job_id)
        return api_response(result)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to run job: {str(e)}",
        )


@router.post("/{job_id}/restart", response_model=dict[str, Any])
async def restart_service(
    job_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("jobs:execute")),
) -> dict[str, Any]:
    """Restart a systemd service job."""
    job = await job_service.get_job(conn, job_id)
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )

    try:
        result = await job_service.restart_service(conn, job_id)
        return api_response(result)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to restart service: {str(e)}",
        )


@router.post("/{job_id}/ping", response_model=dict[str, Any])
async def heartbeat_ping(
    job_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("jobs:execute")),
) -> dict[str, Any]:
    """Record a heartbeat ping for a job."""
    job = await job_service.get_job(conn, job_id)
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )

    # Update last_run_at as heartbeat
    from datetime import datetime, timezone

    await job_service.update_job(conn, job_id, {"last_run_at": datetime.now(timezone.utc)})
    return api_response({"success": True, "job_id": job_id})


@router.get("/{job_id}/executions", response_model=dict[str, Any])
async def get_executions(
    job_id: int,
    skip: int = 0,
    limit: int = 50,
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> dict[str, Any]:
    """Get execution history for a job."""
    job = await job_service.get_job(conn, job_id)
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )

    executions = await job_service.get_job_executions(conn, job_id, skip=skip, limit=limit)
    return api_response(executions)


@router.get("/{job_id}/heartbeat-status", response_model=dict[str, Any])
async def get_heartbeat_status(
    job_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> dict[str, Any]:
    """Get heartbeat status for a job."""
    job = await job_service.get_job(conn, job_id)
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )

    return api_response({
        "job_id": job_id,
        "last_run_at": job.get("last_run_at"),
        "status": job.get("status"),
        "healthcheck_uuid": job.get("healthcheck_uuid"),
    })
