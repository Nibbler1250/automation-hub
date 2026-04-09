"""Healthchecks.io API client for monitoring job heartbeats."""

import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class HealthchecksClient:
    """Client for Healthchecks.io monitoring API."""

    def __init__(self, api_key: str, base_url: str = "https://healthchecks.io") -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self._ping_url = "https://hc-ping.com"

    def _headers(self) -> dict[str, str]:
        return {"X-Api-Key": self.api_key}

    async def list_checks(self, tags: str | None = None) -> list[dict[str, Any]]:
        """List all checks, optionally filtered by tag."""
        url = f"{self.base_url}/api/v3/checks/"
        params: dict[str, str] = {}
        if tags:
            params["tag"] = tags

        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(url, headers=self._headers(), params=params)
            resp.raise_for_status()
            data = resp.json()
            return data.get("checks", [])

    async def create_check(
        self,
        name: str,
        tags: str = "",
        timeout: int = 86400,
        grace: int = 3600,
        schedule: str | None = None,
        tz: str = "America/Toronto",
    ) -> dict[str, Any]:
        """Create a new check.

        Args:
            name: Check display name.
            tags: Space-separated tag list.
            timeout: Expected period between pings in seconds (simple checks).
            grace: Grace period in seconds before alerting.
            schedule: Cron expression (for cron checks, mutually exclusive with timeout).
            tz: Timezone for cron schedule.
        """
        url = f"{self.base_url}/api/v3/checks/"
        payload: dict[str, Any] = {"name": name, "tags": tags, "grace": grace, "tz": tz}
        if schedule:
            payload["schedule"] = schedule
        else:
            payload["timeout"] = timeout

        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(url, headers=self._headers(), json=payload)
            resp.raise_for_status()
            return resp.json()

    async def ping_check(
        self,
        uuid: str,
        status: str = "",
        body: str = "",
    ) -> bool:
        """Ping a check to report success/failure.

        Args:
            uuid: The check's ping UUID.
            status: Empty for success, 'fail' for failure, 'start' for start signal.
            body: Optional body text (logged by healthchecks).
        """
        suffix = f"/{status}" if status else ""
        url = f"{self._ping_url}/{uuid}{suffix}"

        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.post(url, content=body)
                resp.raise_for_status()
                return True
        except (httpx.HTTPStatusError, httpx.RequestError) as e:
            logger.error("Healthchecks ping failed for %s: %s", uuid, e)
            return False

    async def get_check_status(self, uuid: str) -> dict[str, Any] | None:
        """Get current status of a check by UUID."""
        url = f"{self.base_url}/api/v3/checks/{uuid}"

        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(url, headers=self._headers())
            if resp.status_code == 404:
                return None
            resp.raise_for_status()
            return resp.json()

    async def delete_check(self, uuid: str) -> bool:
        """Delete a check by UUID."""
        url = f"{self.base_url}/api/v3/checks/{uuid}"

        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.delete(url, headers=self._headers())
            if resp.status_code == 404:
                return False
            resp.raise_for_status()
            return True
