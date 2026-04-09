"""Pydantic schemas for automation hub automations."""

from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field


class AutomationBase(BaseModel):
    """Base automation schema."""

    name: Annotated[str, Field(min_length=1, max_length=100)]
    automation_type: Annotated[str, Field(min_length=1, max_length=50)]
    schedule: str | None = None
    config: dict[str, Any] = {}
    ai_config: dict[str, Any] | None = None
    action_config: dict[str, Any] = {}


class AutomationCreate(AutomationBase):
    """Schema for creating an automation."""

    project_id: int | None = None


class AutomationUpdate(BaseModel):
    """Schema for updating an automation."""

    name: str | None = None
    automation_type: str | None = None
    schedule: str | None = None
    config: dict[str, Any] | None = None
    ai_config: dict[str, Any] | None = None
    action_config: dict[str, Any] | None = None
    project_id: int | None = None
    is_active: bool | None = None


class AutomationResponse(AutomationBase):
    """Schema for automation response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int | None = None
    is_active: bool
    last_run_at: datetime | None = None
    last_result: dict[str, Any] | None = None
    created_at: datetime


class AutomationResultResponse(BaseModel):
    """Schema for automation execution result."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    automation_id: int
    started_at: datetime
    finished_at: datetime | None = None
    status: str
    input_data: dict[str, Any] | None = None
    ai_response: dict[str, Any] | None = None
    actions_executed: list[dict[str, Any]] = []
    error: str | None = None
    created_at: datetime
