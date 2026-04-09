"""Pydantic schemas for automation hub machines."""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class MachineBase(BaseModel):
    """Base machine schema."""

    name: Annotated[str, Field(min_length=1, max_length=100)]
    hostname: Annotated[str, Field(min_length=1, max_length=255)]
    ssh_user: Annotated[str, Field(min_length=1, max_length=100)]
    ssh_port: int = 22


class MachineCreate(MachineBase):
    """Schema for creating a machine."""

    pass


class MachineUpdate(BaseModel):
    """Schema for updating a machine."""

    name: str | None = None
    hostname: str | None = None
    ssh_user: str | None = None
    ssh_port: int | None = None
    is_active: bool | None = None


class MachineResponse(MachineBase):
    """Schema for machine response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    status: str
    last_seen_at: datetime | None = None
    os_info: str | None = None
    is_active: bool
    created_at: datetime


class SSHTestResult(BaseModel):
    """Result of an SSH connection test."""

    success: bool
    message: str
    os_info: str | None = None
