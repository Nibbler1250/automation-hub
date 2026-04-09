"""Automation Hub - Webhook receiver API endpoint."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncConnection

from app.api.deps import get_tenant_conn
from app.core.response import api_response
from app.services import source_service, feed_service

router = APIRouter(prefix="/auto/webhooks", tags=["auto-webhooks"])


@router.post("/{source_id}", response_model=dict[str, Any])
async def receive_webhook(
    source_id: int,
    request: Request,
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> dict[str, Any]:
    """Receive a webhook payload for a data source."""
    # Verify the source exists and is a webhook type
    source = await source_service.get_source(conn, source_id)
    if not source:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Source not found",
        )

    if source.get("source_type") != "webhook":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Source is not a webhook type",
        )

    if not source.get("is_enabled"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Source is disabled",
        )

    # Vérification du secret webhook
    import json as _json
    config = source.get("config", {})
    if isinstance(config, str):
        try:
            config = _json.loads(config)
        except Exception:
            config = {}
    webhook_secret = config.get("webhook_secret")
    if webhook_secret:
        req_secret = request.headers.get("X-Webhook-Secret", "")
        if req_secret != webhook_secret:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Invalid webhook secret",
            )

    # Parse the request body
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid JSON payload",
        )

    # Create a feed item from the webhook payload
    feed_item = await feed_service.create_feed_item(
        conn,
        {
            "source_id": source_id,
            "title": body.get("title", "Webhook event"),
            "content": body.get("content") or body.get("message") or str(body),
            "url": body.get("url"),
            "item_type": body.get("type", "webhook"),
            "metadata": body,
        },
    )
    return api_response(feed_item)
