"""Middleware d'audit automatique pour les requêtes mutantes."""

import asyncio
import json
import re
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.security import decode_token
from app.db.database import get_connection
from app.services import audit_service

# Pattern pour extraire resource_type et resource_id depuis l'URL
# Ex: /api/v1/auto/projects/42 → resource_type=projects, resource_id=42
URL_PATTERN = re.compile(
    r"/api/v1/auto/(\w+)(?:/(\d+))?"
)

# Méthodes HTTP → actions audit
METHOD_TO_ACTION = {
    "POST": "create",
    "PATCH": "update",
    "PUT": "update",
    "DELETE": "delete",
}


class AuditMiddleware(BaseHTTPMiddleware):
    """Log automatique des requêtes POST/PATCH/PUT/DELETE."""

    async def dispatch(
        self, request: Request, call_next: Any
    ) -> Response:
        # Ne logger que les requêtes mutantes
        if request.method not in METHOD_TO_ACTION:
            return await call_next(request)

        # Lire le body avant le call_next (streaming)
        body_bytes = await request.body()

        response = await call_next(request)

        # Logger seulement les requêtes réussies
        if response.status_code < 400:
            asyncio.create_task(
                self._log_audit(request, body_bytes)
            )

        return response

    async def _log_audit(
        self, request: Request, body_bytes: bytes
    ) -> None:
        """Log l'action en arrière-plan (fire-and-forget)."""
        try:
            # Extraire user du JWT
            user_id, org_id = self._extract_user(request)

            # Parser l'URL
            resource_type, resource_id = self._parse_url(
                str(request.url.path)
            )

            # Parser le body
            payload = self._parse_body(body_bytes)

            # Action
            action = METHOD_TO_ACTION.get(
                request.method, request.method.lower()
            )

            # IP et User-Agent
            ip = request.client.host if request.client else None
            ua = request.headers.get("user-agent", "")[:500]

            async with get_connection() as conn:
                await audit_service.log_action(
                    conn=conn,
                    org_id=org_id,
                    user_id=user_id,
                    action=action,
                    resource_type=resource_type,
                    resource_id=resource_id,
                    payload=payload,
                    ip_address=ip,
                    user_agent=ua,
                )
        except Exception:
            # Ne jamais faire crasher la requête pour un log
            pass

    def _extract_user(
        self, request: Request
    ) -> tuple[int | None, int | None]:
        """Extrait user_id et org_id du JWT (sans dependency chain)."""
        token = request.cookies.get("access_token")
        if not token:
            auth_header = request.headers.get("Authorization", "")
            if auth_header.startswith("Bearer "):
                token = auth_header[7:]
        if not token:
            return None, None

        payload = decode_token(token)
        if not payload:
            return None, None

        sub = payload.get("sub")
        user_id = int(sub) if sub else None
        return user_id, payload.get("org_id")

    def _parse_url(
        self, path: str
    ) -> tuple[str, int | None]:
        """Extrait resource_type et resource_id de l'URL."""
        match = URL_PATTERN.search(path)
        if match:
            resource_type = match.group(1)
            resource_id = (
                int(match.group(2)) if match.group(2) else None
            )
            return resource_type, resource_id
        return "unknown", None

    def _parse_body(
        self, body_bytes: bytes
    ) -> dict[str, Any] | None:
        """Parse le body JSON en excluant les champs sensibles."""
        if not body_bytes:
            return None
        try:
            data = json.loads(body_bytes)
            if isinstance(data, dict):
                return {
                    k: v
                    for k, v in data.items()
                    if k
                    not in ("password", "password_hash", "token")
                }
            return None
        except (json.JSONDecodeError, UnicodeDecodeError):
            return None
