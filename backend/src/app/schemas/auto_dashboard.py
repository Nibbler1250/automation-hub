"""Pydantic schemas for automation hub dashboard."""

from datetime import datetime

from pydantic import BaseModel


class DashboardSummary(BaseModel):
    """Aggregated dashboard summary stats."""

    machines_online: int
    machines_total: int
    jobs_active: int
    jobs_failed: int
    jobs_total: int
    sources_active: int
    automations_active: int
    alerts_unacked: int
    feed_unread: int


class ServiceStatus(BaseModel):
    """Status of a monitored service."""

    name: str
    url: str
    status: str  # online, offline, error
    last_checked_at: datetime | None = None
