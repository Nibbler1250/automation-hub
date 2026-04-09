"""Pydantic schemas for automation hub alert rules and history."""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class AlertRuleBase(BaseModel):
    """Base alert rule schema."""

    name: Annotated[str, Field(min_length=1, max_length=100)]
    condition: Annotated[str, Field(min_length=1, max_length=255)]
    threshold_value: float | None = None
    notify_ntfy: bool = False
    notify_telegram: bool = False
    notify_github: bool = False
    notify_mqtt: bool = False
    cooldown_minutes: int = 15


class AlertRuleCreate(AlertRuleBase):
    """Schema for creating an alert rule."""

    job_id: int | None = None
    machine_id: int | None = None


class AlertRuleUpdate(BaseModel):
    """Schema for updating an alert rule."""

    name: str | None = None
    condition: str | None = None
    threshold_value: float | None = None
    notify_ntfy: bool | None = None
    notify_telegram: bool | None = None
    notify_github: bool | None = None
    notify_mqtt: bool | None = None
    cooldown_minutes: int | None = None
    job_id: int | None = None
    machine_id: int | None = None
    is_active: bool | None = None


class AlertRuleResponse(AlertRuleBase):
    """Schema for alert rule response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: int | None = None
    machine_id: int | None = None
    is_active: bool
    last_triggered_at: datetime | None = None
    created_at: datetime


class AlertHistoryResponse(BaseModel):
    """Schema for alert history entry."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    rule_id: int
    job_id: int | None = None
    machine_id: int | None = None
    severity: str
    message: str
    acknowledged: bool
    acknowledged_at: datetime | None = None
    channels_notified: list[str] = []
    created_at: datetime
