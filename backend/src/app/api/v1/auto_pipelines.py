"""Automation Hub - Pipeline management API endpoints."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncConnection

from app.api.deps import get_tenant_conn, require_permission
from app.core.response import api_response
from app.schemas.pipeline import PipelineCreate, PipelineStepCreate, PipelineUpdate
from app.services import pipeline_service
from app.services.pipeline_engine import get_pipeline_engine

router = APIRouter(prefix="/auto/pipelines", tags=["auto-pipelines"])


@router.get("", response_model=dict[str, Any])
async def list_pipelines(
    skip: int = 0,
    limit: int = 100,
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> dict[str, Any]:
    """List all pipelines."""
    pipelines = await pipeline_service.get_pipelines(conn, skip, limit)
    return api_response(pipelines)


@router.get("/{pipeline_id}", response_model=dict[str, Any])
async def get_pipeline(
    pipeline_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> dict[str, Any]:
    """Get a pipeline by ID with its steps."""
    pipeline = await pipeline_service.get_pipeline(conn, pipeline_id)
    if not pipeline:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pipeline not found",
        )
    return api_response(pipeline)


@router.post("", response_model=dict[str, Any], status_code=status.HTTP_201_CREATED)
async def create_pipeline(
    data: PipelineCreate,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("automations:write")),
) -> dict[str, Any]:
    """Create a new pipeline."""
    pipeline = await pipeline_service.create_pipeline(conn, data.model_dump())
    return api_response(pipeline)


@router.patch("/{pipeline_id}", response_model=dict[str, Any])
async def update_pipeline(
    pipeline_id: int,
    data: PipelineUpdate,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("automations:write")),
) -> dict[str, Any]:
    """Update a pipeline."""
    updated = await pipeline_service.update_pipeline(
        conn, pipeline_id, data.model_dump(exclude_unset=True)
    )
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pipeline not found",
        )
    return api_response(updated)


@router.delete("/{pipeline_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_pipeline(
    pipeline_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("automations:write")),
) -> None:
    """Delete a pipeline and its steps."""
    deleted = await pipeline_service.delete_pipeline(conn, pipeline_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pipeline not found",
        )


@router.post(
    "/{pipeline_id}/steps",
    response_model=dict[str, Any],
    status_code=status.HTTP_201_CREATED,
)
async def add_step(
    pipeline_id: int,
    data: PipelineStepCreate,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("automations:write")),
) -> dict[str, Any]:
    """Add a step to a pipeline."""
    # Verify pipeline exists
    pipeline = await pipeline_service.get_pipeline(conn, pipeline_id)
    if not pipeline:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pipeline not found",
        )
    step = await pipeline_service.add_step(conn, pipeline_id, data.model_dump())
    return api_response(step)


@router.delete(
    "/{pipeline_id}/steps/{step_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_step(
    pipeline_id: int,
    step_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("automations:write")),
) -> None:
    """Remove a step from a pipeline."""
    deleted = await pipeline_service.remove_step(conn, step_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Step not found",
        )


@router.post("/{pipeline_id}/run", response_model=dict[str, Any])
async def run_pipeline(
    pipeline_id: int,
    trigger_data: dict[str, Any] | None = None,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("automations:execute")),
) -> dict[str, Any]:
    """Manually execute a pipeline."""
    # Verify pipeline exists
    pipeline = await pipeline_service.get_pipeline(conn, pipeline_id)
    if not pipeline:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pipeline not found",
        )

    engine = get_pipeline_engine()
    result = await engine.execute_pipeline(pipeline_id, trigger_data or {})
    return api_response(result)


@router.get("/{pipeline_id}/history", response_model=dict[str, Any])
async def get_pipeline_history(
    pipeline_id: int,
    limit: int = 50,
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> dict[str, Any]:
    """Get execution history for a pipeline."""
    executions = await pipeline_service.get_pipeline_executions(
        conn, pipeline_id, limit
    )
    return api_response(executions)
