"""Pydantic schemas for automation hub sources."""

from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field


class SourceBase(BaseModel):
    """Base source schema."""

    name: Annotated[str, Field(min_length=1, max_length=100)]
    source_type: Annotated[str, Field(min_length=1, max_length=50)]
    config: dict[str, Any] = {}
    ai_config: dict[str, Any] | None = None
    poll_schedule: str | None = None


class SourceCreate(SourceBase):
    """Schema for creating a source."""

    project_id: int | None = None


class SourceUpdate(BaseModel):
    """Schema for updating a source."""

    name: str | None = None
    source_type: str | None = None
    config: dict[str, Any] | None = None
    ai_config: dict[str, Any] | None = None
    poll_schedule: str | None = None
    project_id: int | None = None
    is_active: bool | None = None


class SourceResponse(SourceBase):
    """Schema for source response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int | None = None
    is_active: bool
    last_polled_at: datetime | None = None
    last_error: str | None = None
    created_at: datetime
