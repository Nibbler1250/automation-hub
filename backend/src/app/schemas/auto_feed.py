"""Pydantic schemas for automation hub feed items."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class FeedItemResponse(BaseModel):
    """Schema for feed item response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    source_id: int | None = None
    project_id: int | None = None
    title: str
    content: str | None = None
    url: str | None = None
    author: str | None = None
    published_at: datetime | None = None
    item_type: str
    ai_summary: str | None = None
    is_read: bool
    is_starred: bool
    is_saved: bool
    tags: list[str] = []
    created_at: datetime


class FeedItemUpdate(BaseModel):
    """Schema for updating a feed item."""

    is_read: bool | None = None
    is_starred: bool | None = None
    is_saved: bool | None = None


class FeedFilter(BaseModel):
    """Schema for filtering feed items."""

    source_id: int | None = None
    project_id: int | None = None
    item_type: str | None = None
    is_read: bool | None = None
    is_starred: bool | None = None
    date_from: datetime | None = None
    date_to: datetime | None = None


class FeedDigest(BaseModel):
    """Schema for a feed digest summary."""

    summary: str
    item_count: int
    generated_at: datetime
