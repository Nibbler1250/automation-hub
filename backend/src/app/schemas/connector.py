"""Pydantic schemas for connectors."""

from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field


class ConnectorCreate(BaseModel):
    """Schema for creating a connector."""

    name: Annotated[str, Field(min_length=1, max_length=200)]
    connector_type: Annotated[str, Field(min_length=1, max_length=50)]
    config: dict[str, Any] = {}
    organization_id: int | None = None
    is_active: bool = True


class ConnectorUpdate(BaseModel):
    """Schema for updating a connector."""

    name: str | None = None
    config: dict[str, Any] | None = None
    is_active: bool | None = None


class ConnectorResponse(BaseModel):
    """Schema for connector response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    organization_id: int | None = None
    name: str
    connector_type: str
    config: dict[str, Any] = {}
    is_active: bool
    last_sync_at: datetime | None = None
    last_error: str | None = None
    created_at: datetime
    updated_at: datetime | None = None
