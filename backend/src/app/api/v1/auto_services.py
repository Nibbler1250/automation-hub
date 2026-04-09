"""Automation Hub - External service status API endpoint."""

import asyncio
import logging
from typing import Any

import httpx
from fastapi import APIRouter

from app.core.response import api_response

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auto/services", tags=["auto-services"])

# External services to check. Override at runtime via the auto/services API
# or replace this list with values from your configuration.
SERVICES: list[dict[str, str]] = []


async def _check_service(client: httpx.AsyncClient, service: dict[str, str]) -> dict[str, Any]:
    """Check a single service and return its status."""
    try:
        resp = await client.get(service["url"], timeout=5.0)
        return {
            "name": service["name"],
            "url": service["url"],
            "status": "up" if resp.status_code < 500 else "degraded",
            "status_code": resp.status_code,
        }
    except Exception as exc:
        logger.debug("Service %s unreachable: %s", service["name"], exc)
        return {
            "name": service["name"],
            "url": service["url"],
            "status": "down",
            "error": str(exc),
        }


@router.get("/status", response_model=dict[str, Any])
async def get_all_services_status() -> dict[str, Any]:
    """Get status of all external services."""
    async with httpx.AsyncClient() as client:
        results = await asyncio.gather(
            *[_check_service(client, svc) for svc in SERVICES]
        )
    return api_response(list(results))
