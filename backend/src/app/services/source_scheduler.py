"""Background scheduler that polls active sources based on their cron schedule."""

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

from croniter import croniter
from sqlalchemy import select, update

from app.db.database import get_connection
from app.models.sources import sources

logger = logging.getLogger(__name__)


class SourceScheduler:
    """Background task that checks source poll schedules and triggers polling."""

    def __init__(self) -> None:
        self._running = False
        self._check_interval = 30  # seconds between schedule checks

    async def start(self) -> None:
        """Start the scheduler loop."""
        self._running = True
        logger.info("Source scheduler starting (initial delay 15s)...")
        await asyncio.sleep(15)
        logger.info("Source scheduler active (check interval=%ds)", self._check_interval)
        while self._running:
            try:
                await self._check_due_sources()
            except Exception as e:
                logger.error("Source scheduler error: %s", e)
            await asyncio.sleep(self._check_interval)

    async def stop(self) -> None:
        """Stop the scheduler loop."""
        self._running = False
        logger.info("Source scheduler stopped")

    async def _check_due_sources(self) -> None:
        """Check all active sources and poll those that are due."""
        async with get_connection() as conn:
            result = await conn.execute(
                select(sources).where(
                    (sources.c.is_active == True)  # noqa: E712
                    & (sources.c.poll_schedule.isnot(None))
                )
            )
            source_list = [dict(row._mapping) for row in result.fetchall()]

        now = datetime.now(timezone.utc)
        due_sources: list[dict[str, Any]] = []

        for source in source_list:
            schedule = source.get("poll_schedule")
            if not schedule:
                continue

            try:
                if not croniter.is_valid(schedule):
                    logger.warning(
                        "Invalid cron schedule '%s' for source %d (%s)",
                        schedule,
                        source["id"],
                        source["name"],
                    )
                    continue
            except (ValueError, KeyError):
                continue

            last_polled = source.get("last_polled_at")
            if last_polled:
                if isinstance(last_polled, str):
                    last_polled = datetime.fromisoformat(last_polled)
                if last_polled.tzinfo is None:
                    last_polled = last_polled.replace(tzinfo=timezone.utc)

                # Check if we've passed the next scheduled time
                cron = croniter(schedule, last_polled)
                next_run = cron.get_next(datetime)
                if next_run.tzinfo is None:
                    next_run = next_run.replace(tzinfo=timezone.utc)
                if now >= next_run:
                    due_sources.append(source)
            else:
                # Never polled -> due now
                due_sources.append(source)

        if due_sources:
            logger.info("Polling %d due source(s)", len(due_sources))
            tasks = [self._poll_source(s) for s in due_sources]
            await asyncio.gather(*tasks, return_exceptions=True)

    async def _poll_source(self, source: dict[str, Any]) -> None:
        """Poll a single source and update its last_polled_at.

        The actual collection logic depends on source_type and is extensible.
        """
        source_id = source["id"]
        source_type = source.get("source_type", "unknown")
        logger.info("Polling source %d (%s) type=%s", source_id, source["name"], source_type)

        try:
            # Dispatch to type-specific collector
            await self._collect_source(source)

            # Update last_polled_at on success
            async with get_connection() as conn:
                await conn.execute(
                    update(sources)
                    .where(sources.c.id == source_id)
                    .values(
                        last_polled_at=datetime.now(timezone.utc),
                        last_error=None,
                        updated_at=datetime.now(timezone.utc),
                    )
                )
                await conn.commit()

        except Exception as e:
            logger.error("Failed to poll source %d (%s): %s", source_id, source["name"], e)
            async with get_connection() as conn:
                await conn.execute(
                    update(sources)
                    .where(sources.c.id == source_id)
                    .values(
                        last_error=str(e)[:1000],
                        updated_at=datetime.now(timezone.utc),
                    )
                )
                await conn.commit()

    async def _collect_source(self, source: dict[str, Any]) -> None:
        """Collect data from a source based on its type.

        Override or extend this method for each source_type.
        Currently supports: rss (via Miniflux), github, gmail, webhook.
        """
        import json

        source_type = source.get("source_type", "")
        config = source.get("config", {})
        if isinstance(config, str):
            try:
                config = json.loads(config)
            except json.JSONDecodeError:
                config = {}

        if source_type == "rss" and config.get("miniflux_feed_id"):
            await self._collect_rss(source, config)
        elif source_type == "github" and config.get("repo"):
            await self._collect_github(source, config)
        else:
            logger.debug(
                "No collector implemented for source type '%s' (source %d)",
                source_type,
                source["id"],
            )

    async def _collect_rss(self, source: dict[str, Any], config: dict[str, Any]) -> None:
        """Collect new entries from a Miniflux feed."""
        from app.services.integrations.miniflux_client import MinifluxClient

        base_url = config.get("miniflux_url", "")
        api_key = config.get("miniflux_api_key", "")
        feed_id = config.get("miniflux_feed_id")

        if not base_url or not api_key or not feed_id:
            raise ValueError("Miniflux config incomplete (need url, api_key, feed_id)")

        client = MinifluxClient(base_url, api_key)
        data = await client.get_feed_entries(feed_id, status="unread", limit=50)
        entries = data.get("entries", [])

        if entries:
            from app.services.feed_service import create_feed_item

            async with get_connection() as conn:
                for entry in entries:
                    await create_feed_item(conn, {
                        "source_id": source["id"],
                        "project_id": source.get("project_id"),
                        "title": entry.get("title"),
                        "content": entry.get("content"),
                        "url": entry.get("url"),
                        "author": entry.get("author"),
                        "published_at": entry.get("published_at"),
                        "item_type": "rss",
                    })

        logger.info("Collected %d RSS entries for source %d", len(entries), source["id"])

    async def _collect_github(self, source: dict[str, Any], config: dict[str, Any]) -> None:
        """Collect new issues/discussions from a GitHub repository."""
        import httpx

        repo = config.get("repo", "")
        token = config.get("github_token", "")
        if not repo:
            raise ValueError("GitHub config missing 'repo'")

        headers: dict[str, str] = {"Accept": "application/vnd.github+json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"

        # Fetch recent issues
        url = f"https://api.github.com/repos/{repo}/issues"
        params = {"state": "open", "per_page": 20, "sort": "updated", "direction": "desc"}

        async with httpx.AsyncClient(timeout=15) as http:
            resp = await http.get(url, headers=headers, params=params)
            resp.raise_for_status()
            issues = resp.json()

        if issues:
            from app.services.feed_service import create_feed_item

            async with get_connection() as conn:
                for issue in issues:
                    # Skip pull requests
                    if issue.get("pull_request"):
                        continue
                    await create_feed_item(conn, {
                        "source_id": source["id"],
                        "project_id": source.get("project_id"),
                        "title": issue.get("title"),
                        "content": issue.get("body"),
                        "url": issue.get("html_url"),
                        "author": issue.get("user", {}).get("login"),
                        "published_at": issue.get("created_at"),
                        "item_type": "issue",
                    })

        logger.info("Collected %d GitHub issues for source %d", len(issues), source["id"])


# ---------------------------------------------------------------------------
# Module-level singleton
# ---------------------------------------------------------------------------

_scheduler: SourceScheduler | None = None


def get_source_scheduler() -> SourceScheduler:
    """Get or create the singleton SourceScheduler instance."""
    global _scheduler
    if _scheduler is None:
        _scheduler = SourceScheduler()
    return _scheduler
