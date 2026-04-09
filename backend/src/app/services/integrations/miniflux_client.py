"""Miniflux RSS reader API client."""

import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class MinifluxClient:
    """Client for the Miniflux v2 API."""

    def __init__(self, base_url: str, api_key: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key

    def _headers(self) -> dict[str, str]:
        return {"X-Auth-Token": self.api_key}

    async def list_feeds(self) -> list[dict[str, Any]]:
        """List all subscribed feeds."""
        url = f"{self.base_url}/v1/feeds"
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(url, headers=self._headers())
            resp.raise_for_status()
            return resp.json()

    async def get_feed_entries(
        self,
        feed_id: int,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
        direction: str = "desc",
        order: str = "published_at",
    ) -> dict[str, Any]:
        """Get entries for a specific feed.

        Args:
            feed_id: Feed identifier.
            status: Filter by status (read, unread, removed).
            limit: Number of entries to return.
            offset: Pagination offset.
            direction: Sort direction (asc, desc).
            order: Sort field (id, status, published_at, created_at, category_title, category_id).

        Returns:
            Dict with 'total' count and 'entries' list.
        """
        url = f"{self.base_url}/v1/feeds/{feed_id}/entries"
        params: dict[str, Any] = {
            "limit": limit,
            "offset": offset,
            "direction": direction,
            "order": order,
        }
        if status:
            params["status"] = status

        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(url, headers=self._headers(), params=params)
            resp.raise_for_status()
            return resp.json()

    async def create_feed(
        self,
        feed_url: str,
        category_id: int = 0,
        crawler: bool = False,
    ) -> dict[str, Any]:
        """Subscribe to a new feed.

        Args:
            feed_url: URL of the RSS/Atom feed.
            category_id: Category to assign (0 for default).
            crawler: Whether to fetch full content.
        """
        url = f"{self.base_url}/v1/feeds"
        payload: dict[str, Any] = {
            "feed_url": feed_url,
            "crawler": crawler,
        }
        if category_id:
            payload["category_id"] = category_id

        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(url, headers=self._headers(), json=payload)
            resp.raise_for_status()
            return resp.json()

    async def refresh_feed(self, feed_id: int) -> bool:
        """Trigger a manual refresh of a feed.

        Returns True if the refresh was accepted.
        """
        url = f"{self.base_url}/v1/feeds/{feed_id}/refresh"
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.put(url, headers=self._headers())
                resp.raise_for_status()
                return True
        except httpx.HTTPStatusError as e:
            logger.error("Miniflux refresh failed for feed %d: %s", feed_id, e)
            return False
