"""Ntfy.sh push notification client."""

import logging

import httpx

logger = logging.getLogger(__name__)


class NtfyClient:
    """Client for sending push notifications via ntfy.sh."""

    def __init__(self, base_url: str, default_topic: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.default_topic = default_topic

    async def send(
        self,
        message: str,
        title: str = "",
        priority: str = "default",
        tags: list[str] | None = None,
        topic: str | None = None,
    ) -> None:
        """Send a push notification via ntfy.

        Args:
            message: Notification body text.
            title: Notification title.
            priority: One of min, low, default, high, urgent.
            tags: Optional emoji/tag list (e.g. ["warning", "skull"]).
            topic: Override the default topic.
        """
        target_topic = topic or self.default_topic
        headers: dict[str, str] = {}
        if title:
            headers["Title"] = title
        if priority:
            headers["Priority"] = priority
        if tags:
            headers["Tags"] = ",".join(tags)

        url = f"{self.base_url}/{target_topic}"
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.post(url, content=message, headers=headers)
                resp.raise_for_status()
                logger.debug("Ntfy notification sent to %s", target_topic)
        except httpx.HTTPStatusError as e:
            logger.error("Ntfy HTTP error %d: %s", e.response.status_code, e.response.text)
            raise
        except httpx.RequestError as e:
            logger.error("Ntfy request error: %s", e)
            raise
