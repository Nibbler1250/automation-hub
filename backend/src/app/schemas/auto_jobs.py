"""Pydantic schemas for automation hub jobs."""

from datetime import datetime
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class JobAction(StrEnum):
    """Allowed job actions."""

    ENABLE = "enable"
    DISABLE = "disable"
    RUN = "run"
    RESTART = "restart"


class JobBase(BaseModel):
    """Base job schema."""

    name: Annotated[str, Field(min_length=1, max_length=100)]
    job_type: Annotated[str, Field(min_length=1, max_length=50)]
    schedule: str | None = None
    command: str | None = None
    description: str | None = None


class JobCreate(JobBase):
    """Schema for creating a job."""

    machine_id: int
    project_id: int | None = None


class JobUpdate(BaseModel):
    """Schema for updating a job."""

    description: str | None = None
    project_id: int | None = None
    schedule: str | None = None
    command: str | None = None


class JobResponse(JobBase):
    """Schema for job response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    machine_id: int
    project_id: int | None = None
    status: str
    is_managed: bool
    healthcheck_uuid: str | None = None
    last_run_at: datetime | None = None
    next_run_at: datetime | None = None
    last_exit_code: int | None = None
    created_at: datetime


class JobActionRequest(BaseModel):
    """Schema for requesting a job action."""

    action: JobAction
