"""Pydantic schemas for automation pipelines."""

from typing import Annotated, Any

from pydantic import BaseModel, Field


class PipelineCreate(BaseModel):
    """Schema for creating a pipeline."""

    name: Annotated[str, Field(min_length=1, max_length=200)]
    description: str | None = None
    trigger_type: Annotated[str, Field(min_length=1, max_length=50)]
    trigger_config: dict[str, Any] = {}
    is_active: bool = True


class PipelineUpdate(BaseModel):
    """Schema for updating a pipeline."""

    name: str | None = None
    description: str | None = None
    trigger_type: str | None = None
    trigger_config: dict[str, Any] | None = None
    is_active: bool | None = None


class PipelineStepCreate(BaseModel):
    """Schema for adding a step to a pipeline."""

    step_order: int
    automation_id: int
    input_mapping: dict[str, Any] | None = None
    condition: dict[str, Any] | None = None
    on_error: str = "stop"
