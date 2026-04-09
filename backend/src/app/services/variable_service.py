"""Service CRUD pour automation_variables avec chiffrement Fernet (AES-256)."""

import copy
import logging
import re
from datetime import datetime, timezone
from typing import Any

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import delete, insert, select, update
from sqlalchemy.ext.asyncio import AsyncConnection

from app.core.config import get_settings
from app.models.automation_variables import automation_variables

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Chiffrement Fernet
# ---------------------------------------------------------------------------

_fernet: Fernet | None = None
_fernet_checked = False

KEY_PATTERN = re.compile(r"^[A-Z_][A-Z0-9_]*$")
VAR_PLACEHOLDER = re.compile(r"\{\{([A-Z_][A-Z0-9_]*)\}\}")


def _get_fernet() -> Fernet | None:
    """Retourne l'instance Fernet ou None si pas de clé configurée."""
    global _fernet, _fernet_checked
    if _fernet_checked:
        return _fernet
    _fernet_checked = True
    key = get_settings().encryption_key
    if not key:
        logger.warning(
            "ENCRYPTION_KEY non configuree — secrets stockes en clair"
        )
        return None
    try:
        _fernet = Fernet(key.encode())
        return _fernet
    except Exception:
        logger.error("ENCRYPTION_KEY invalide — secrets stockes en clair")
        return None


def _encrypt(value: str) -> str:
    """Chiffre une valeur. Retourne en clair si pas de clé."""
    f = _get_fernet()
    if f is None:
        return value
    return f.encrypt(value.encode()).decode()


def _decrypt(value: str) -> str:
    """Déchiffre une valeur. Retourne telle quelle si pas chiffrable."""
    f = _get_fernet()
    if f is None:
        return value
    try:
        return f.decrypt(value.encode()).decode()
    except InvalidToken:
        # Valeur pas chiffrée (migration, clé changée)
        return value


def _mask_row(row: dict[str, Any]) -> dict[str, Any]:
    """Masque la valeur si is_secret."""
    if row.get("is_secret"):
        row["value"] = "••••••••"
    return row


def _normalize_key(key: str) -> str:
    """Normalise et valide la clé."""
    key = key.strip().upper()
    if not KEY_PATTERN.match(key):
        raise ValueError(
            f"Cle invalide: '{key}'. "
            "Utiliser UPPER_SNAKE_CASE (A-Z, 0-9, _)"
        )
    return key


# ---------------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------------


async def get_variables(
    conn: AsyncConnection, automation_id: int
) -> list[dict[str, Any]]:
    """Liste les variables d'une automation (secrets masqués)."""
    result = await conn.execute(
        select(automation_variables)
        .where(automation_variables.c.automation_id == automation_id)
        .order_by(automation_variables.c.key)
    )
    return [_mask_row(dict(r._mapping)) for r in result.fetchall()]


async def get_global_variables(
    conn: AsyncConnection,
) -> list[dict[str, Any]]:
    """Liste les variables globales (automation_id IS NULL), secrets masqués."""
    result = await conn.execute(
        select(automation_variables)
        .where(automation_variables.c.automation_id.is_(None))
        .order_by(automation_variables.c.key)
    )
    return [_mask_row(dict(r._mapping)) for r in result.fetchall()]


async def get_variable(
    conn: AsyncConnection, var_id: int
) -> dict[str, Any] | None:
    """Variable par ID (secret masqué)."""
    result = await conn.execute(
        select(automation_variables)
        .where(automation_variables.c.id == var_id)
    )
    row = result.fetchone()
    if not row:
        return None
    return _mask_row(dict(row._mapping))


async def reveal_variable(
    conn: AsyncConnection, var_id: int
) -> dict[str, Any] | None:
    """Retourne la variable avec la valeur déchiffrée (admin only)."""
    result = await conn.execute(
        select(automation_variables)
        .where(automation_variables.c.id == var_id)
    )
    row = result.fetchone()
    if not row:
        return None
    data = dict(row._mapping)
    if data.get("is_secret"):
        data["value"] = _decrypt(data["value"])
    return data


async def create_variable(
    conn: AsyncConnection, data: dict[str, Any]
) -> dict[str, Any]:
    """Crée une variable. Chiffre si is_secret."""
    data["key"] = _normalize_key(data["key"])
    if data.get("is_secret") and data.get("value"):
        data["value"] = _encrypt(data["value"])
    result = await conn.execute(
        insert(automation_variables).values(**data)
        .returning(automation_variables)
    )
    await conn.commit()
    row = result.fetchone()
    return _mask_row(dict(row._mapping)) if row else {}


async def update_variable(
    conn: AsyncConnection, var_id: int, data: dict[str, Any]
) -> dict[str, Any] | None:
    """Met à jour une variable. Re-chiffre si nécessaire."""
    if "key" in data and data["key"] is not None:
        data["key"] = _normalize_key(data["key"])
    # Si on change la valeur d'un secret, chiffrer
    if "value" in data and data["value"] is not None:
        # Vérifier si c'est un secret (existant ou nouveau)
        is_secret = data.get("is_secret")
        if is_secret is None:
            # Lire l'état actuel
            existing = await conn.execute(
                select(automation_variables.c.is_secret)
                .where(automation_variables.c.id == var_id)
            )
            row = existing.fetchone()
            is_secret = row[0] if row else False
        if is_secret:
            data["value"] = _encrypt(data["value"])
    # Si on transforme en secret sans changer la valeur, chiffrer l'existante
    if data.get("is_secret") and "value" not in data:
        existing = await conn.execute(
            select(automation_variables.c.value)
            .where(automation_variables.c.id == var_id)
        )
        row = existing.fetchone()
        if row:
            data["value"] = _encrypt(row[0])

    data["updated_at"] = datetime.now(timezone.utc)
    result = await conn.execute(
        update(automation_variables)
        .where(automation_variables.c.id == var_id)
        .values(**data)
        .returning(automation_variables)
    )
    await conn.commit()
    row = result.fetchone()
    if not row:
        return None
    return _mask_row(dict(row._mapping))


async def delete_variable(conn: AsyncConnection, var_id: int) -> bool:
    """Supprime une variable."""
    result = await conn.execute(
        delete(automation_variables)
        .where(automation_variables.c.id == var_id)
    )
    await conn.commit()
    return result.rowcount > 0


# ---------------------------------------------------------------------------
# Bulk operations
# ---------------------------------------------------------------------------


def parse_env_text(text: str) -> list[dict[str, Any]]:
    """Parse du texte format .env en liste de {key, value, is_secret}."""
    entries: list[dict[str, Any]] = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        # Strip 'export ' prefix
        if line.startswith("export "):
            line = line[7:]
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        # Strip surrounding quotes
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
            value = value[1:-1]
        entries.append({
            "key": key,
            "value": value,
            "is_secret": False,
        })
    return entries


async def bulk_upsert_variables(
    conn: AsyncConnection,
    automation_id: int | None,
    entries: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Upsert multiple variables par key."""
    for entry in entries:
        entry["key"] = _normalize_key(entry["key"])
        # Vérifier si la variable existe déjà
        query = (
            select(automation_variables)
            .where(automation_variables.c.key == entry["key"])
        )
        if automation_id is not None:
            query = query.where(
                automation_variables.c.automation_id == automation_id
            )
        else:
            query = query.where(
                automation_variables.c.automation_id.is_(None)
            )
        existing = await conn.execute(query)
        row = existing.fetchone()
        if row:
            # Update
            update_data = {"value": entry["value"]}
            if entry.get("is_secret"):
                update_data["value"] = _encrypt(entry["value"])
                update_data["is_secret"] = True
            update_data["updated_at"] = datetime.now(timezone.utc)
            await conn.execute(
                update(automation_variables)
                .where(automation_variables.c.id == row._mapping["id"])
                .values(**update_data)
            )
        else:
            # Insert
            insert_data = {
                "automation_id": automation_id,
                "key": entry["key"],
                "value": entry["value"],
                "is_secret": entry.get("is_secret", False),
                "description": entry.get("description"),
            }
            if insert_data["is_secret"] and insert_data["value"]:
                insert_data["value"] = _encrypt(insert_data["value"])
            await conn.execute(
                insert(automation_variables).values(**insert_data)
            )
    await conn.commit()
    if automation_id is not None:
        return await get_variables(conn, automation_id)
    return await get_global_variables(conn)


# ---------------------------------------------------------------------------
# Variable resolution
# ---------------------------------------------------------------------------


def resolve_variables(
    config: dict[str, Any] | None,
    variables: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """Résout les {{VAR_NAME}} dans un dict de config. Deep-walk récursif."""
    if config is None:
        return None
    if not variables:
        return config

    var_map = {v["key"]: v["value"] for v in variables}
    resolved = copy.deepcopy(config)
    _resolve_deep(resolved, var_map)
    return resolved


def _resolve_deep(obj: Any, var_map: dict[str, str]) -> Any:
    """Walk récursif pour résoudre les placeholders."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, str):
                obj[k] = VAR_PLACEHOLDER.sub(
                    lambda m: var_map.get(m.group(1), m.group(0)), v
                )
            elif isinstance(v, (dict, list)):
                _resolve_deep(v, var_map)
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            if isinstance(item, str):
                obj[i] = VAR_PLACEHOLDER.sub(
                    lambda m: var_map.get(m.group(1), m.group(0)), item
                )
            elif isinstance(item, (dict, list)):
                _resolve_deep(item, var_map)


async def get_raw_variables(
    conn: AsyncConnection, automation_id: int
) -> list[dict[str, Any]]:
    """Variables avec valeurs déchiffrées (pour resolve au runtime).

    Merges global variables (automation_id IS NULL) with automation-specific
    variables. Automation-specific variables take precedence over globals
    when keys conflict.
    """
    # Fetch global variables first
    global_result = await conn.execute(
        select(automation_variables)
        .where(automation_variables.c.automation_id.is_(None))
    )
    var_map: dict[str, dict[str, Any]] = {}
    for r in global_result.fetchall():
        data = dict(r._mapping)
        if data.get("is_secret"):
            data["value"] = _decrypt(data["value"])
        var_map[data["key"]] = data

    # Fetch automation-specific variables (override globals)
    auto_result = await conn.execute(
        select(automation_variables)
        .where(automation_variables.c.automation_id == automation_id)
    )
    for r in auto_result.fetchall():
        data = dict(r._mapping)
        if data.get("is_secret"):
            data["value"] = _decrypt(data["value"])
        var_map[data["key"]] = data

    return list(var_map.values())


async def get_raw_global_variables(
    conn: AsyncConnection,
) -> list[dict[str, Any]]:
    """Variables globales avec valeurs déchiffrées."""
    result = await conn.execute(
        select(automation_variables)
        .where(automation_variables.c.automation_id.is_(None))
    )
    rows = []
    for r in result.fetchall():
        data = dict(r._mapping)
        if data.get("is_secret"):
            data["value"] = _decrypt(data["value"])
        rows.append(data)
    return rows
