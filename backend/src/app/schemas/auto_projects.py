"""Pydantic schemas for automation hub projects."""

from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field


class ProjectBase(BaseModel):
    """Base project schema."""

    name: Annotated[str, Field(min_length=1, max_length=100)]
    description: str | None = None
    icon: str | None = None
    color: str | None = None


class ProjectCreate(ProjectBase):
    """Schema for creating a project."""

    pass


class ProjectUpdate(BaseModel):
    """Schema for updating a project."""

    name: str | None = None
    description: str | None = None
    icon: str | None = None
    color: str | None = None
    is_active: bool | None = None


class ProjectResponse(ProjectBase):
    """Schema for project response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    is_active: bool
    created_at: datetime
    updated_at: datetime | None = None


class ProjectDetail(ProjectResponse):
    """Project with all its items."""

    jobs: list[Any] = []
    sources: list[Any] = []
    automations: list[Any] = []
