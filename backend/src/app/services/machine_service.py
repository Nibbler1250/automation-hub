"""Machine service for CRUD operations and SSH connectivity testing."""

import logging
from datetime import datetime, timezone
from typing import Any

import os

import asyncssh
from sqlalchemy import delete, insert, select, update
from sqlalchemy.ext.asyncio import AsyncConnection

from app.core.config import get_settings

from app.models.machines import machines

logger = logging.getLogger(__name__)


async def get_machines(
    conn: AsyncConnection, skip: int = 0, limit: int = 100, active_only: bool = False
) -> list[dict[str, Any]]:
    """Get all machines with pagination."""
    query = select(machines).order_by(machines.c.name).offset(skip).limit(limit)
    if active_only:
        query = query.where(machines.c.is_active == True)  # noqa: E712
    result = await conn.execute(query)
    return [dict(row._mapping) for row in result.fetchall()]


async def get_machine(conn: AsyncConnection, machine_id: int) -> dict[str, Any] | None:
    """Get a machine by ID."""
    result = await conn.execute(select(machines).where(machines.c.id == machine_id))
    row = result.fetchone()
    return dict(row._mapping) if row else None


async def create_machine(conn: AsyncConnection, data: dict[str, Any]) -> dict[str, Any]:
    """Create a new machine."""
    result = await conn.execute(insert(machines).values(**data).returning(machines))
    await conn.commit()
    row = result.fetchone()
    return dict(row._mapping) if row else {}


async def update_machine(
    conn: AsyncConnection, machine_id: int, data: dict[str, Any]
) -> dict[str, Any] | None:
    """Update a machine."""
    data["updated_at"] = datetime.now(timezone.utc)
    result = await conn.execute(
        update(machines)
        .where(machines.c.id == machine_id)
        .values(**data)
        .returning(machines)
    )
    await conn.commit()
    row = result.fetchone()
    return dict(row._mapping) if row else None


async def delete_machine(conn: AsyncConnection, machine_id: int) -> bool:
    """Delete a machine."""
    result = await conn.execute(delete(machines).where(machines.c.id == machine_id))
    await conn.commit()
    return result.rowcount > 0


async def test_ssh(conn: AsyncConnection, machine_id: int) -> dict[str, Any]:
    """Test SSH connectivity to a machine and return status info."""
    machine = await get_machine(conn, machine_id)
    if not machine:
        return {"success": False, "message": "Machine not found", "os_info": None}

    hostname = machine["hostname"]
    ssh_user = machine["ssh_user"]
    ssh_port = machine["ssh_port"]

    try:
        async with asyncssh.connect(
            hostname,
            port=ssh_port,
            username=ssh_user,
            known_hosts=os.path.expanduser(get_settings().ssh_known_hosts_path),
            connect_timeout=10,
        ) as ssh_conn:
            # Collect OS info
            result = await ssh_conn.run("uname -a", check=False)
            os_info = result.stdout.strip() if result.stdout else "unknown"

            # Update machine status
            await conn.execute(
                update(machines)
                .where(machines.c.id == machine_id)
                .values(
                    status="online",
                    last_seen_at=datetime.now(timezone.utc),
                    os_info=os_info,
                    updated_at=datetime.now(timezone.utc),
                )
            )
            await conn.commit()

            return {"success": True, "message": "SSH connection successful", "os_info": os_info}

    except asyncssh.DisconnectError as e:
        msg = f"SSH disconnect: {e}"
    except asyncssh.ConnectionLost as e:
        msg = f"SSH connection lost: {e}"
    except OSError as e:
        msg = f"Connection error: {e}"
    except Exception as e:
        msg = f"SSH error: {e}"

    logger.warning("SSH test failed for %s@%s:%d - %s", ssh_user, hostname, ssh_port, msg)

    # Update machine status to offline
    await conn.execute(
        update(machines)
        .where(machines.c.id == machine_id)
        .values(
            status="offline",
            updated_at=datetime.now(timezone.utc),
        )
    )
    await conn.commit()

    return {"success": False, "message": msg, "os_info": None}


async def update_machine_status(
    conn: AsyncConnection,
    machine_id: int,
    status: str,
    os_info: str | None = None,
) -> dict[str, Any] | None:
    """Update machine status and last_seen_at timestamp."""
    values: dict[str, Any] = {
        "status": status,
        "updated_at": datetime.now(timezone.utc),
    }
    if status == "online":
        values["last_seen_at"] = datetime.now(timezone.utc)
    if os_info is not None:
        values["os_info"] = os_info

    result = await conn.execute(
        update(machines)
        .where(machines.c.id == machine_id)
        .values(**values)
        .returning(machines)
    )
    await conn.commit()
    row = result.fetchone()
    return dict(row._mapping) if row else None
