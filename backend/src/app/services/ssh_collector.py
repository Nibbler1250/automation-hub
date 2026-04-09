"""SSH polling engine for collecting crontab and systemd service states."""

import asyncio
import logging
import re
from datetime import datetime, timezone
from typing import Any

import os

import asyncssh
from sqlalchemy import insert, select, update

from app.core.config import get_settings

from app.db.database import get_connection
from app.models.jobs import jobs
from app.models.machines import machines

logger = logging.getLogger(__name__)

# Cron macros mapped to equivalent schedule expressions
_CRON_MACROS: dict[str, str] = {
    "@reboot": "@reboot",
    "@yearly": "0 0 1 1 *",
    "@annually": "0 0 1 1 *",
    "@monthly": "0 0 1 * *",
    "@weekly": "0 0 * * 0",
    "@daily": "0 0 * * *",
    "@midnight": "0 0 * * *",
    "@hourly": "0 * * * *",
}


class SSHCollector:
    """Background service that polls machines via SSH to collect job states."""

    def __init__(self) -> None:
        self._running = False
        self._poll_interval = 60  # seconds

    async def start(self) -> None:
        """Start the polling loop."""
        self._running = True
        logger.info("SSH collector starting (initial delay 30s)...")
        await asyncio.sleep(30)  # Wait for app to fully start
        logger.info("SSH collector polling loop started (interval=%ds)", self._poll_interval)
        while self._running:
            try:
                await self._poll_all_machines()
            except Exception as e:
                logger.error("SSH collector error: %s", e)
            await asyncio.sleep(self._poll_interval)

    async def stop(self) -> None:
        """Stop the polling loop."""
        self._running = False
        logger.info("SSH collector stopped")

    async def _poll_all_machines(self) -> None:
        """Poll all active machines in parallel."""
        async with get_connection() as conn:
            result = await conn.execute(
                select(machines).where(machines.c.is_active == True)  # noqa: E712
            )
            machine_list = [dict(row._mapping) for row in result.fetchall()]

        if not machine_list:
            return

        tasks = [self._poll_machine(m) for m in machine_list]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        for machine, result in zip(machine_list, results):
            if isinstance(result, Exception):
                logger.error(
                    "Failed to poll machine %s: %s", machine["name"], result
                )

    async def _poll_machine(self, machine: dict[str, Any]) -> None:
        """Connect to a machine via SSH and collect crontab + systemd states."""
        hostname = machine["hostname"]
        ssh_user = machine["ssh_user"]
        ssh_port = machine["ssh_port"]
        machine_id = machine["id"]

        try:
            async with asyncssh.connect(
                hostname,
                port=ssh_port,
                username=ssh_user,
                known_hosts=os.path.expanduser(get_settings().ssh_known_hosts_path),
                connect_timeout=15,
            ) as conn:
                # Update machine status to online
                async with get_connection() as db:
                    await db.execute(
                        update(machines)
                        .where(machines.c.id == machine_id)
                        .values(
                            status="online",
                            last_seen_at=datetime.now(timezone.utc),
                            updated_at=datetime.now(timezone.utc),
                        )
                    )
                    await db.commit()

                # Collect jobs
                await self._collect_crontab(conn, machine_id)
                await self._collect_systemd_services(conn, machine_id)

        except (asyncssh.DisconnectError, asyncssh.ConnectionLost, OSError) as e:
            logger.warning("SSH connection failed for %s@%s:%d - %s", ssh_user, hostname, ssh_port, e)
            async with get_connection() as db:
                # Check previous status for transition detection
                prev_status = machine.get("status")
                await db.execute(
                    update(machines)
                    .where(machines.c.id == machine_id)
                    .values(
                        status="offline",
                        updated_at=datetime.now(timezone.utc),
                    )
                )
                await db.commit()

                # Detect offline transition -> create alert
                if prev_status == "online":
                    from app.services.alert_service import create_alert

                    await create_alert(db, {
                        "machine_id": machine_id,
                        "severity": "critical",
                        "message": f"Machine '{machine['name']}' went offline",
                    })

    async def _collect_crontab(
        self, conn: asyncssh.SSHClientConnection, machine_id: int
    ) -> None:
        """Collect and parse crontab entries from the remote machine."""
        output = await self._run_remote_command(conn, "crontab -l 2>/dev/null || true")
        if not output.strip():
            return

        entries = self._parse_crontab(output)

        async with get_connection() as db:
            for entry in entries:
                # Check if job already exists
                existing = await db.execute(
                    select(jobs).where(
                        (jobs.c.machine_id == machine_id)
                        & (jobs.c.name == entry["name"])
                        & (jobs.c.job_type == "crontab")
                    )
                )
                existing_row = existing.fetchone()

                if existing_row:
                    # Update existing job
                    await db.execute(
                        update(jobs)
                        .where(jobs.c.id == existing_row._mapping["id"])
                        .values(
                            schedule=entry["schedule"],
                            command=entry["command"],
                            status="active",
                            is_managed=entry.get("is_managed", False),
                            updated_at=datetime.now(timezone.utc),
                        )
                    )
                else:
                    # Create new job
                    await db.execute(
                        insert(jobs).values(
                            machine_id=machine_id,
                            name=entry["name"],
                            job_type="crontab",
                            schedule=entry["schedule"],
                            command=entry["command"],
                            status="active",
                            is_managed=entry.get("is_managed", False),
                        )
                    )
            await db.commit()

    def _parse_crontab(self, output: str) -> list[dict[str, Any]]:
        """Parse crontab output into a list of job entries.

        Handles:
        - Regular entries: * * * * * command
        - Macros: @reboot, @daily, @hourly, etc.
        - Comments starting with #
        - Environment variables (MAILTO=, SHELL=, etc.)
        - Managed entries with tag: # managed:cron-dashboard:{id}
        """
        entries: list[dict[str, Any]] = []

        for line in output.strip().split("\n"):
            line = line.strip()

            # Skip empty lines
            if not line:
                continue

            # Skip pure comments (but not managed tags)
            if line.startswith("#"):
                continue

            # Skip environment variable assignments
            if re.match(r"^[A-Z_]+=", line):
                continue

            # Check for managed tag
            is_managed = False
            managed_id = None
            managed_match = re.search(r"#\s*managed:cron-dashboard:(\d+)", line)
            if managed_match:
                is_managed = True
                managed_id = int(managed_match.group(1))
                # Strip the tag from the line for parsing
                line = line[: managed_match.start()].strip()

            # Try cron macros first
            macro_match = re.match(r"^(@\w+)\s+(.+)$", line)
            if macro_match:
                macro = macro_match.group(1).lower()
                command = macro_match.group(2).strip()
                if macro in _CRON_MACROS:
                    schedule = _CRON_MACROS[macro]
                    name = self._derive_job_name(command, managed_id)
                    entries.append({
                        "name": name,
                        "schedule": schedule,
                        "command": command,
                        "is_managed": is_managed,
                    })
                continue

            # Standard 5-field cron entry
            cron_match = re.match(
                r"^(\S+\s+\S+\s+\S+\s+\S+\s+\S+)\s+(.+)$", line
            )
            if cron_match:
                schedule = cron_match.group(1)
                command = cron_match.group(2).strip()
                name = self._derive_job_name(command, managed_id)
                entries.append({
                    "name": name,
                    "schedule": schedule,
                    "command": command,
                    "is_managed": is_managed,
                })

        return entries

    @staticmethod
    def _derive_job_name(command: str, managed_id: int | None = None) -> str:
        """Derive a human-readable name from a cron command."""
        if managed_id is not None:
            return f"cron-managed-{managed_id}"

        # Use the basename of the first command/script in the entry
        # Strip redirections, pipes, etc. for the name
        first_cmd = command.split("|")[0].split(">")[0].split("&&")[0].strip()
        # Get the last path component
        parts = first_cmd.split()
        if parts:
            # Skip common interpreters
            cmd = parts[0]
            if cmd in ("bash", "sh", "python", "python3", "perl", "ruby", "node"):
                cmd = parts[1] if len(parts) > 1 else cmd
            # Extract basename
            name = cmd.rsplit("/", 1)[-1]
            # Limit length
            return name[:100] if name else "unknown-cron"
        return "unknown-cron"

    async def _collect_systemd_services(
        self, conn: asyncssh.SSHClientConnection, machine_id: int
    ) -> None:
        """Collect systemd user service states from the remote machine."""
        # List all user services
        output = await self._run_remote_command(
            conn,
            "systemctl --user list-units --type=service --all --no-pager --no-legend 2>/dev/null || true",
        )

        if not output.strip():
            return

        service_names: list[str] = []
        for line in output.strip().split("\n"):
            line = line.strip()
            if not line:
                continue
            # Format: UNIT LOAD ACTIVE SUB DESCRIPTION...
            parts = line.split(None, 4)
            if len(parts) >= 4:
                unit_name = parts[0]
                # Skip session/dbus/systemd internal services
                if any(
                    unit_name.startswith(p)
                    for p in ("dbus", "systemd-", "pipewire", "pulseaudio", "xdg-", "app-")
                ):
                    continue
                service_names.append(unit_name)

        # Get detailed status for each service
        for unit_name in service_names:
            props = await self._get_service_properties(conn, unit_name)
            if not props:
                continue

            active_state = props.get("ActiveState", "unknown")
            sub_state = props.get("SubState", "")

            # Map systemd states to our status
            if active_state == "active" and sub_state == "running":
                status = "running"
            elif active_state == "active":
                status = "active"
            elif active_state == "inactive":
                status = "inactive"
            elif active_state == "failed":
                status = "failed"
            else:
                status = "unknown"

            # Parse timestamps
            last_run_at = self._parse_systemd_timestamp(
                props.get("ExecMainStartTimestamp", "")
            )

            async with get_connection() as db:
                existing = await db.execute(
                    select(jobs).where(
                        (jobs.c.machine_id == machine_id)
                        & (jobs.c.name == unit_name)
                        & (jobs.c.job_type == "systemd_service")
                    )
                )
                existing_row = existing.fetchone()

                update_data: dict[str, Any] = {
                    "status": status,
                    "updated_at": datetime.now(timezone.utc),
                }
                if last_run_at:
                    update_data["last_run_at"] = last_run_at

                exit_status = props.get("ExecMainStatus")
                if exit_status and exit_status.isdigit():
                    update_data["last_exit_code"] = int(exit_status)

                if existing_row:
                    prev_status = existing_row._mapping.get("status")
                    await db.execute(
                        update(jobs)
                        .where(jobs.c.id == existing_row._mapping["id"])
                        .values(**update_data)
                    )

                    # Detect transition to failed
                    if status == "failed" and prev_status != "failed":
                        from app.services.alert_service import create_alert

                        await create_alert(db, {
                            "job_id": existing_row._mapping["id"],
                            "machine_id": machine_id,
                            "severity": "error",
                            "message": f"Service '{unit_name}' changed to failed state",
                        })
                else:
                    await db.execute(
                        insert(jobs).values(
                            machine_id=machine_id,
                            name=unit_name,
                            job_type="systemd_service",
                            status=status,
                            last_run_at=last_run_at,
                            last_exit_code=int(exit_status) if exit_status and exit_status.isdigit() else None,
                        )
                    )

                await db.commit()

    async def _get_service_properties(
        self, conn: asyncssh.SSHClientConnection, unit_name: str
    ) -> dict[str, str]:
        """Get systemd service properties via 'systemctl --user show'."""
        props_to_get = [
            "ActiveState",
            "SubState",
            "ExecMainStartTimestamp",
            "ExecMainExitTimestamp",
            "ExecMainStatus",
        ]
        property_arg = ",".join(props_to_get)

        output = await self._run_remote_command(
            conn,
            f"systemctl --user show {unit_name} --property={property_arg} 2>/dev/null || true",
        )

        props: dict[str, str] = {}
        for line in output.strip().split("\n"):
            line = line.strip()
            if "=" in line:
                key, _, value = line.partition("=")
                props[key.strip()] = value.strip()

        return props

    @staticmethod
    def _parse_systemd_timestamp(ts: str) -> datetime | None:
        """Parse a systemd timestamp string into a datetime.

        Example input: 'Thu 2026-03-13 22:00:01 EDT'
        """
        if not ts or ts in ("n/a", "0", ""):
            return None
        # Strip the day-of-week prefix if present
        parts = ts.split()
        if len(parts) >= 4:
            # 'Thu 2026-03-13 22:00:01 EDT' -> '2026-03-13 22:00:01'
            date_str = f"{parts[1]} {parts[2]}"
            try:
                return datetime.strptime(date_str, "%Y-%m-%d %H:%M:%S").replace(
                    tzinfo=timezone.utc
                )
            except ValueError:
                pass
        # Fallback: try direct parse
        try:
            return datetime.fromisoformat(ts)
        except ValueError:
            return None

    async def _run_remote_command(
        self, conn: asyncssh.SSHClientConnection, command: str
    ) -> str:
        """Run a command on the remote machine and return stdout."""
        result = await conn.run(command, check=False, timeout=30)
        return result.stdout or ""


# ---------------------------------------------------------------------------
# Module-level singleton
# ---------------------------------------------------------------------------

_collector: SSHCollector | None = None


def get_ssh_collector() -> SSHCollector:
    """Get or create the singleton SSHCollector instance."""
    global _collector
    if _collector is None:
        _collector = SSHCollector()
    return _collector
