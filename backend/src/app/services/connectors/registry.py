"""Connector registry - maps connector types to their implementations."""

from __future__ import annotations

from typing import Any

from app.services.connectors.base import ConnectorBase
from app.services.connectors.gmail_connector import GmailConnector

CONNECTOR_REGISTRY: dict[str, type[ConnectorBase]] = {
    "gmail": GmailConnector,
}


def get_connector(connector_type: str) -> ConnectorBase:
    """Get a connector instance by type."""
    cls = CONNECTOR_REGISTRY.get(connector_type)
    if not cls:
        raise ValueError(f"Unknown connector type: {connector_type}")
    return cls()


def get_available_types() -> list[dict[str, Any]]:
    """Get all available connector types with their config schemas."""
    return [
        {"type": key, "schema": cls().get_config_schema()}
        for key, cls in CONNECTOR_REGISTRY.items()
    ]
