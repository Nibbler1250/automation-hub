"""TenantConnection — wrapper transparent pour isolation multi-tenant.

Intercepte les statements SQLAlchemy Core pour injecter
automatiquement organization_id sur les tables scopées.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import Insert, Select, Update, Delete
from sqlalchemy.ext.asyncio import AsyncConnection

# Tables qui sont filtrées par organization_id
TENANT_TABLES = frozenset({
    "projects",
    "machines",
    "jobs",
    "sources",
    "feed_items",
    "auto_automations",
    "automation_results",
    "execution_history",
    "alert_rules",
    "alert_history",
    "ai_skills",
    "automation_pipelines",
    "fiscal_transactions",
    "fiscal_factures",
    "fiscal_config",
    "automation_variables",
})


class TenantConnection:
    """Wrappe AsyncConnection pour injecter org_id automatiquement.

    - SELECT : ajoute WHERE organization_id = org_id
    - INSERT : injecte organization_id dans les values
    - UPDATE/DELETE : ajoute WHERE organization_id = org_id
    """

    def __init__(self, conn: AsyncConnection, org_id: int) -> None:
        self._conn = conn
        self._org_id = org_id

    @property
    def org_id(self) -> int:
        return self._org_id

    async def execute(self, statement: Any, *args: Any, **kwargs: Any) -> Any:
        """Intercepte et modifie le statement avant exécution."""
        statement = self._inject_tenant(statement)
        return await self._conn.execute(statement, *args, **kwargs)

    async def commit(self) -> None:
        await self._conn.commit()

    async def rollback(self) -> None:
        await self._conn.rollback()

    async def close(self) -> None:
        await self._conn.close()

    def begin(self) -> Any:
        return self._conn.begin()

    def _inject_tenant(self, stmt: Any) -> Any:
        """Modifie le statement pour ajouter le filtre org_id."""
        if isinstance(stmt, Select):
            return self._inject_select(stmt)
        if isinstance(stmt, Insert):
            return self._inject_insert(stmt)
        if isinstance(stmt, (Update, Delete)):
            return self._inject_update_delete(stmt)
        # Statements non-DML (DDL, text, etc.) : passer tel quel
        return stmt

    def _inject_select(self, stmt: Select) -> Select:
        """Ajoute WHERE organization_id = org_id aux SELECT."""
        for frm in stmt.froms:
            table_name = getattr(frm, "name", None)
            if table_name and table_name in TENANT_TABLES:
                col = frm.c.organization_id
                stmt = stmt.where(col == self._org_id)
        return stmt

    def _inject_insert(self, stmt: Insert) -> Insert:
        """Injecte organization_id dans les values d'un INSERT."""
        table_name = stmt.table.name
        if table_name in TENANT_TABLES:
            # Ajouter org_id aux values si pas déjà présent
            params = stmt.compile().params or {}
            if "organization_id" not in params:
                stmt = stmt.values(organization_id=self._org_id)
        return stmt

    def _inject_update_delete(self, stmt: Update | Delete) -> Update | Delete:
        """Ajoute WHERE organization_id = org_id aux UPDATE/DELETE."""
        table_name = stmt.table.name
        if table_name in TENANT_TABLES:
            col = stmt.table.c.organization_id
            stmt = stmt.where(col == self._org_id)
        return stmt
