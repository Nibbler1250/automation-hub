"""Job service for CRUD operations and execution management."""

import json
import logging
from datetime import datetime, timezone
from typing import Any

import os

import asyncssh
from sqlalchemy import delete, desc, insert, select, update
from sqlalchemy.ext.asyncio import AsyncConnection

from app.core.config import get_settings

from app.models.execution_history import execution_history
from app.models.jobs import jobs
from app.models.machines import machines

logger = logging.getLogger(__name__)


async def get_jobs(
    conn: AsyncConnection,
    skip: int = 0,
    limit: int = 100,
    machine_id: int | None = None,
    project_id: int | None = None,
    job_type: str | None = None,
    status: str | None = None,
) -> list[dict[str, Any]]:
    """Get all jobs with optional filters and pagination."""
    query = select(jobs).order_by(jobs.c.name).offset(skip).limit(limit)
    if machine_id is not None:
        query = query.where(jobs.c.machine_id == machine_id)
    if project_id is not None:
        query = query.where(jobs.c.project_id == project_id)
    if job_type is not None:
        query = query.where(jobs.c.job_type == job_type)
    if status is not None:
        query = query.where(jobs.c.status == status)
    result = await conn.execute(query)
    return [dict(row._mapping) for row in result.fetchall()]


async def get_job(conn: AsyncConnection, job_id: int) -> dict[str, Any] | None:
    """Get a job by ID."""
    result = await conn.execute(select(jobs).where(jobs.c.id == job_id))
    row = result.fetchone()
    return dict(row._mapping) if row else None


async def create_job(conn: AsyncConnection, data: dict[str, Any]) -> dict[str, Any]:
    """Create a new job."""
    result = await conn.execute(insert(jobs).values(**data).returning(jobs))
    await conn.commit()
    row = result.fetchone()
    return dict(row._mapping) if row else {}


async def update_job(
    conn: AsyncConnection, job_id: int, data: dict[str, Any]
) -> dict[str, Any] | None:
    """Update a job."""
    data["updated_at"] = datetime.now(timezone.utc)
    result = await conn.execute(
        update(jobs).where(jobs.c.id == job_id).values(**data).returning(jobs)
    )
    await conn.commit()
    row = result.fetchone()
    return dict(row._mapping) if row else None


async def delete_job(conn: AsyncConnection, job_id: int) -> bool:
    """Delete a job and its execution history."""
    await conn.execute(delete(execution_history).where(execution_history.c.job_id == job_id))
    result = await conn.execute(delete(jobs).where(jobs.c.id == job_id))
    await conn.commit()
    return result.rowcount > 0


async def get_job_executions(
    conn: AsyncConnection, job_id: int, skip: int = 0, limit: int = 50
) -> list[dict[str, Any]]:
    """Get execution history for a job."""
    result = await conn.execute(
        select(execution_history)
        .where(execution_history.c.job_id == job_id)
        .order_by(desc(execution_history.c.started_at))
        .offset(skip)
        .limit(limit)
    )
    return [dict(row._mapping) for row in result.fetchall()]


async def record_execution(
    conn: AsyncConnection, data: dict[str, Any]
) -> dict[str, Any]:
    """Record a job execution in history."""
    result = await conn.execute(
        insert(execution_history).values(**data).returning(execution_history)
    )

    # Update job's last_run_at and last_exit_code
    job_update: dict[str, Any] = {
        "last_run_at": data.get("started_at", datetime.now(timezone.utc)),
        "updated_at": datetime.now(timezone.utc),
    }
    if "exit_code" in data:
        job_update["last_exit_code"] = data["exit_code"]
    if "status" in data:
        job_update["status"] = "running" if data["status"] == "running" else data["status"]

    await conn.execute(
        update(jobs).where(jobs.c.id == data["job_id"]).values(**job_update)
    )
    await conn.commit()
    row = result.fetchone()
    return dict(row._mapping) if row else {}


async def _get_ssh_connection(
    conn: AsyncConnection, job_id: int
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """Get job and its machine for SSH operations."""
    job = await get_job(conn, job_id)
    if not job:
        return None, None
    machine_result = await conn.execute(
        select(machines).where(machines.c.id == job["machine_id"])
    )
    machine_row = machine_result.fetchone()
    machine = dict(machine_row._mapping) if machine_row else None
    return job, machine


async def create_crontab_entry(
    conn: AsyncConnection, job_id: int
) -> dict[str, Any]:
    """Create a crontab entry on the remote machine via SSH."""
    job, machine = await _get_ssh_connection(conn, job_id)
    if not job or not machine:
        return {"success": False, "message": "Job or machine not found"}
    if job["job_type"] != "crontab":
        return {"success": False, "message": "Job is not a crontab type"}

    schedule = job.get("schedule", "")
    command = job.get("command", "")
    tag = f"# managed:cron-dashboard:{job_id}"
    entry = f"{schedule} {command} {tag}"

    try:
        async with asyncssh.connect(
            machine["hostname"],
            port=machine["ssh_port"],
            username=machine["ssh_user"],
            known_hosts=os.path.expanduser(get_settings().ssh_known_hosts_path),
            connect_timeout=10,
        ) as ssh_conn:
            # Get current crontab
            result = await ssh_conn.run("crontab -l 2>/dev/null || true", check=False)
            current = result.stdout or ""

            # Check if entry already exists
            if tag in current:
                # Replace existing entry
                lines = current.strip().split("\n")
                lines = [l for l in lines if tag not in l]
                lines.append(entry)
                new_crontab = "\n".join(lines) + "\n"
            else:
                new_crontab = current.rstrip("\n") + "\n" + entry + "\n"

            # Write new crontab
            result = await ssh_conn.run(
                f"echo {_shell_quote(new_crontab)} | crontab -", check=False
            )
            if result.exit_status != 0:
                return {
                    "success": False,
                    "message": f"Failed to write crontab: {result.stderr}",
                }

            # Mark job as managed
            await update_job(conn, job_id, {"is_managed": True, "status": "active"})
            return {"success": True, "message": "Crontab entry created"}

    except Exception as e:
        logger.error("Failed to create crontab entry for job %d: %s", job_id, e)
        return {"success": False, "message": str(e)}


async def delete_crontab_entry(
    conn: AsyncConnection, job_id: int
) -> dict[str, Any]:
    """Delete a managed crontab entry from the remote machine."""
    job, machine = await _get_ssh_connection(conn, job_id)
    if not job or not machine:
        return {"success": False, "message": "Job or machine not found"}

    tag = f"# managed:cron-dashboard:{job_id}"

    try:
        async with asyncssh.connect(
            machine["hostname"],
            port=machine["ssh_port"],
            username=machine["ssh_user"],
            known_hosts=os.path.expanduser(get_settings().ssh_known_hosts_path),
            connect_timeout=10,
        ) as ssh_conn:
            result = await ssh_conn.run("crontab -l 2>/dev/null || true", check=False)
            current = result.stdout or ""

            lines = current.strip().split("\n")
            lines = [l for l in lines if tag not in l]
            new_crontab = "\n".join(lines) + "\n" if lines else ""

            result = await ssh_conn.run(
                f"echo {_shell_quote(new_crontab)} | crontab -", check=False
            )
            if result.exit_status != 0:
                return {
                    "success": False,
                    "message": f"Failed to update crontab: {result.stderr}",
                }

            await update_job(conn, job_id, {"is_managed": False})
            return {"success": True, "message": "Crontab entry deleted"}

    except Exception as e:
        logger.error("Failed to delete crontab entry for job %d: %s", job_id, e)
        return {"success": False, "message": str(e)}


async def enable_job(conn: AsyncConnection, job_id: int) -> dict[str, Any] | None:
    """Enable a job (set status to active)."""
    return await update_job(conn, job_id, {"status": "active"})


async def disable_job(conn: AsyncConnection, job_id: int) -> dict[str, Any] | None:
    """Disable a job (set status to inactive)."""
    return await update_job(conn, job_id, {"status": "inactive"})


async def run_job(conn: AsyncConnection, job_id: int) -> dict[str, Any]:
    """Manually trigger a job execution on the remote machine."""
    job, machine = await _get_ssh_connection(conn, job_id)
    if not job or not machine:
        return {"success": False, "message": "Job or machine not found"}

    command = job.get("command")
    if not command and job["job_type"] == "systemd_service":
        command = f"systemctl --user restart {job['name']}"

    if not command:
        return {"success": False, "message": "No command to execute"}

    started_at = datetime.now(timezone.utc)

    try:
        async with asyncssh.connect(
            machine["hostname"],
            port=machine["ssh_port"],
            username=machine["ssh_user"],
            known_hosts=os.path.expanduser(get_settings().ssh_known_hosts_path),
            connect_timeout=10,
        ) as ssh_conn:
            result = await ssh_conn.run(command, check=False, timeout=300)
            finished_at = datetime.now(timezone.utc)
            duration = (finished_at - started_at).total_seconds()

            status = "success" if result.exit_status == 0 else "failed"
            output = (result.stdout or "") + (result.stderr or "")

            execution = await record_execution(conn, {
                "job_id": job_id,
                "started_at": started_at,
                "finished_at": finished_at,
                "exit_code": result.exit_status,
                "status": status,
                "output": output[:10000],  # Truncate to 10k chars
                "duration_seconds": duration,
                "triggered_by": "manual",
            })

            return {"success": True, "message": f"Job completed with status: {status}", "execution": execution}

    except Exception as e:
        finished_at = datetime.now(timezone.utc)
        duration = (finished_at - started_at).total_seconds()
        logger.error("Failed to run job %d: %s", job_id, e)

        await record_execution(conn, {
            "job_id": job_id,
            "started_at": started_at,
            "finished_at": finished_at,
            "exit_code": -1,
            "status": "failed",
            "output": str(e),
            "duration_seconds": duration,
            "triggered_by": "manual",
        })

        return {"success": False, "message": str(e)}


async def restart_service(conn: AsyncConnection, job_id: int) -> dict[str, Any]:
    """Restart a systemd service on the remote machine."""
    job, machine = await _get_ssh_connection(conn, job_id)
    if not job or not machine:
        return {"success": False, "message": "Job or machine not found"}
    if job["job_type"] != "systemd_service":
        return {"success": False, "message": "Job is not a systemd service"}

    try:
        async with asyncssh.connect(
            machine["hostname"],
            port=machine["ssh_port"],
            username=machine["ssh_user"],
            known_hosts=os.path.expanduser(get_settings().ssh_known_hosts_path),
            connect_timeout=10,
        ) as ssh_conn:
            result = await ssh_conn.run(
                f"systemctl --user restart {job['name']}", check=False, timeout=30
            )
            if result.exit_status != 0:
                return {
                    "success": False,
                    "message": f"Restart failed: {result.stderr or result.stdout}",
                }

            await update_job(conn, job_id, {"status": "running"})
            return {"success": True, "message": f"Service {job['name']} restarted"}

    except Exception as e:
        logger.error("Failed to restart service %s: %s", job.get("name"), e)
        return {"success": False, "message": str(e)}


def _shell_quote(s: str) -> str:
    """Quote a string for safe shell usage."""
    return "'" + s.replace("'", "'\\''") + "'"
