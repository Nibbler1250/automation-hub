"""Base connector interface for all data source connectors."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class ConnectorItem:
    """Item unifie retourne par tous les connectors."""

    source_id: str
    title: str
    content: str
    sender: str
    date: datetime
    amount: float | None = None
    currency: str = "CAD"
    category: str | None = None
    attachments: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    item_type: str = "email"  # invoice, email, notification, rss, webhook


class ConnectorBase(ABC):
    """Interface de base pour tous les connectors."""

    @abstractmethod
    async def fetch_items(
        self, config: dict, since: datetime | None = None
    ) -> list[ConnectorItem]:
        ...

    @abstractmethod
    async def test_connection(self, config: dict) -> dict[str, Any]:
        ...

    @abstractmethod
    def get_config_schema(self) -> dict[str, Any]:
        """Retourne le JSON Schema de la config pour ce type de connector."""
        ...

    @property
    @abstractmethod
    def connector_type(self) -> str:
        ...
