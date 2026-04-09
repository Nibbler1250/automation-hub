"""Alert service for rules, history, evaluation, and dispatch."""

import json
import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import delete, desc, insert, select, update
from sqlalchemy.ext.asyncio import AsyncConnection

from app.models.alert_rules import alert_history, alert_rules
from app.models.jobs import jobs
from app.models.machines import machines

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Alert Rules CRUD
# ---------------------------------------------------------------------------

async def get_alert_rules(
    conn: AsyncConnection,
    skip: int = 0,
    limit: int = 100,
    active_only: bool = False,
) -> list[dict[str, Any]]:
    """Get all alert rules with optional filtering."""
    query = select(alert_rules).order_by(alert_rules.c.name).offset(skip).limit(limit)
    if active_only:
        query = query.where(alert_rules.c.is_active == True)  # noqa: E712
    result = await conn.execute(query)
    return [dict(row._mapping) for row in result.fetchall()]


async def get_alert_rule(
    conn: AsyncConnection, rule_id: int
) -> dict[str, Any] | None:
    """Get an alert rule by ID."""
    result = await conn.execute(
        select(alert_rules).where(alert_rules.c.id == rule_id)
    )
    row = result.fetchone()
    return dict(row._mapping) if row else None


async def create_alert_rule(
    conn: AsyncConnection, data: dict[str, Any]
) -> dict[str, Any]:
    """Create a new alert rule."""
    result = await conn.execute(
        insert(alert_rules).values(**data).returning(alert_rules)
    )
    await conn.commit()
    row = result.fetchone()
    return dict(row._mapping) if row else {}


async def update_alert_rule(
    conn: AsyncConnection, rule_id: int, data: dict[str, Any]
) -> dict[str, Any] | None:
    """Update an alert rule."""
    data["updated_at"] = datetime.now(timezone.utc)
    result = await conn.execute(
        update(alert_rules)
        .where(alert_rules.c.id == rule_id)
        .values(**data)
        .returning(alert_rules)
    )
    await conn.commit()
    row = result.fetchone()
    return dict(row._mapping) if row else None


async def delete_alert_rule(conn: AsyncConnection, rule_id: int) -> bool:
    """Delete an alert rule (keeps history)."""
    result = await conn.execute(
        delete(alert_rules).where(alert_rules.c.id == rule_id)
    )
    await conn.commit()
    return result.rowcount > 0


# ---------------------------------------------------------------------------
# Alert History
# ---------------------------------------------------------------------------

async def get_alert_history(
    conn: AsyncConnection,
    skip: int = 0,
    limit: int = 50,
    rule_id: int | None = None,
    job_id: int | None = None,
    machine_id: int | None = None,
    acknowledged: bool | None = None,
) -> list[dict[str, Any]]:
    """Get alert history with optional filters."""
    query = (
        select(alert_history)
        .order_by(desc(alert_history.c.created_at))
        .offset(skip)
        .limit(limit)
    )
    if rule_id is not None:
        query = query.where(alert_history.c.rule_id == rule_id)
    if job_id is not None:
        query = query.where(alert_history.c.job_id == job_id)
    if machine_id is not None:
        query = query.where(alert_history.c.machine_id == machine_id)
    if acknowledged is not None:
        query = query.where(alert_history.c.acknowledged == acknowledged)

    result = await conn.execute(query)
    rows = []
    for row in result.fetchall():
        data = dict(row._mapping)
        if data.get("channels_notified") and isinstance(data["channels_notified"], str):
            try:
                data["channels_notified"] = json.loads(data["channels_notified"])
            except json.JSONDecodeError:
                pass
        rows.append(data)
    return rows


async def create_alert(
    conn: AsyncConnection, data: dict[str, Any]
) -> dict[str, Any]:
    """Create an alert history entry."""
    if "channels_notified" in data and not isinstance(data["channels_notified"], str):
        data["channels_notified"] = json.dumps(data["channels_notified"])

    result = await conn.execute(
        insert(alert_history).values(**data).returning(alert_history)
    )

    # Update rule last_triggered_at
    if data.get("rule_id"):
        await conn.execute(
            update(alert_rules)
            .where(alert_rules.c.id == data["rule_id"])
            .values(last_triggered_at=datetime.now(timezone.utc))
        )

    await conn.commit()
    row = result.fetchone()
    if not row:
        return {}
    out = dict(row._mapping)
    if out.get("channels_notified") and isinstance(out["channels_notified"], str):
        try:
            out["channels_notified"] = json.loads(out["channels_notified"])
        except json.JSONDecodeError:
            pass
    return out


async def acknowledge_alert(
    conn: AsyncConnection,
    alert_id: int,
    acknowledged_by: str | None = None,
) -> dict[str, Any] | None:
    """Acknowledge an alert."""
    result = await conn.execute(
        update(alert_history)
        .where(alert_history.c.id == alert_id)
        .values(
            acknowledged=True,
            acknowledged_at=datetime.now(timezone.utc),
            acknowledged_by=acknowledged_by,
        )
        .returning(alert_history)
    )
    await conn.commit()
    row = result.fetchone()
    if not row:
        return None
    out = dict(row._mapping)
    if out.get("channels_notified") and isinstance(out["channels_notified"], str):
        try:
            out["channels_notified"] = json.loads(out["channels_notified"])
        except json.JSONDecodeError:
            pass
    return out


# ---------------------------------------------------------------------------
# Alert Evaluation
# ---------------------------------------------------------------------------

async def evaluate_alerts(conn: AsyncConnection) -> list[dict[str, Any]]:
    """Evaluate all active alert rules against current job/machine states.

    Returns a list of triggered alerts that were created.
    """
    rules = await get_alert_rules(conn, active_only=True)
    triggered: list[dict[str, Any]] = []
    now = datetime.now(timezone.utc)

    for rule in rules:
        # Check cooldown
        if rule.get("last_triggered_at"):
            last = rule["last_triggered_at"]
            if isinstance(last, str):
                last = datetime.fromisoformat(last)
            if last.tzinfo is None:
                last = last.replace(tzinfo=timezone.utc)
            cooldown_seconds = (rule.get("cooldown_minutes") or 60) * 60
            if (now - last).total_seconds() < cooldown_seconds:
                continue

        alert_data = await _evaluate_rule(conn, rule, now)
        if alert_data:
            alert = await create_alert(conn, alert_data)
            await dispatch_alert(conn, alert, rule)
            triggered.append(alert)

    return triggered


async def _evaluate_rule(
    conn: AsyncConnection, rule: dict[str, Any], now: datetime
) -> dict[str, Any] | None:
    """Evaluate a single alert rule. Returns alert data if triggered, None otherwise."""
    condition = rule["condition"]

    if condition == "job_failed" and rule.get("job_id"):
        job_result = await conn.execute(
            select(jobs).where(jobs.c.id == rule["job_id"])
        )
        job = job_result.fetchone()
        if job:
            job_data = dict(job._mapping)
            if job_data.get("status") == "failed" or (
                job_data.get("last_exit_code") is not None
                and job_data["last_exit_code"] != 0
            ):
                return {
                    "rule_id": rule["id"],
                    "job_id": rule["job_id"],
                    "machine_id": rule.get("machine_id"),
                    "severity": "error",
                    "message": f"Job '{job_data['name']}' failed (exit code: {job_data.get('last_exit_code')})",
                }

    elif condition == "service_down" and rule.get("job_id"):
        job_result = await conn.execute(
            select(jobs).where(jobs.c.id == rule["job_id"])
        )
        job = job_result.fetchone()
        if job:
            job_data = dict(job._mapping)
            if job_data.get("status") in ("inactive", "failed", "dead"):
                return {
                    "rule_id": rule["id"],
                    "job_id": rule["job_id"],
                    "machine_id": rule.get("machine_id"),
                    "severity": "critical",
                    "message": f"Service '{job_data['name']}' is down (status: {job_data.get('status')})",
                }

    elif condition == "no_run_in_hours" and rule.get("job_id"):
        threshold_hours = float(rule.get("threshold_value") or 24)
        job_result = await conn.execute(
            select(jobs).where(jobs.c.id == rule["job_id"])
        )
        job = job_result.fetchone()
        if job:
            job_data = dict(job._mapping)
            last_run = job_data.get("last_run_at")
            if last_run:
                if isinstance(last_run, str):
                    last_run = datetime.fromisoformat(last_run)
                if last_run.tzinfo is None:
                    last_run = last_run.replace(tzinfo=timezone.utc)
                hours_since = (now - last_run).total_seconds() / 3600
                if hours_since > threshold_hours:
                    return {
                        "rule_id": rule["id"],
                        "job_id": rule["job_id"],
                        "machine_id": rule.get("machine_id"),
                        "severity": "warning",
                        "message": (
                            f"Job '{job_data['name']}' has not run in "
                            f"{hours_since:.1f} hours (threshold: {threshold_hours}h)"
                        ),
                    }
            else:
                # Never ran
                return {
                    "rule_id": rule["id"],
                    "job_id": rule["job_id"],
                    "machine_id": rule.get("machine_id"),
                    "severity": "warning",
                    "message": f"Job '{job_data['name']}' has never run",
                }

    elif condition == "machine_offline" and rule.get("machine_id"):
        machine_result = await conn.execute(
            select(machines).where(machines.c.id == rule["machine_id"])
        )
        machine = machine_result.fetchone()
        if machine:
            machine_data = dict(machine._mapping)
            if machine_data.get("status") in ("offline", "unknown"):
                return {
                    "rule_id": rule["id"],
                    "job_id": rule.get("job_id"),
                    "machine_id": rule["machine_id"],
                    "severity": "critical",
                    "message": f"Machine '{machine_data['name']}' is {machine_data.get('status')}",
                }

    return None


async def dispatch_alert(
    conn: AsyncConnection,
    alert: dict[str, Any],
    rule: dict[str, Any],
) -> None:
    """Dispatch an alert to configured notification channels."""
    channels_notified: list[str] = []

    if rule.get("notify_ntfy"):
        try:
            from app.services.integrations.ntfy_client import NtfyClient

            client = NtfyClient(
                base_url="https://ntfy.sh",
                default_topic="automation-hub-alerts",
            )
            severity = alert.get("severity", "warning")
            priority = {"critical": "urgent", "error": "high", "warning": "default"}.get(
                severity, "default"
            )
            tags = [severity]
            await client.send(
                message=alert.get("message", ""),
                title=f"[{severity.upper()}] Alert",
                priority=priority,
                tags=tags,
            )
            channels_notified.append("ntfy")
        except Exception as e:
            logger.error("Failed to send ntfy alert: %s", e)

    if rule.get("notify_mqtt"):
        try:
            # Publish via MQTT if available
            import aiomqtt

            async with aiomqtt.Client("localhost", 1883) as mqtt:
                await mqtt.publish(
                    "automation-hub/alerts",
                    json.dumps(alert, default=str),
                )
            channels_notified.append("mqtt")
        except Exception as e:
            logger.error("Failed to send MQTT alert: %s", e)

    # Update alert with channels notified
    if channels_notified:
        await conn.execute(
            update(alert_history)
            .where(alert_history.c.id == alert["id"])
            .values(channels_notified=json.dumps(channels_notified))
        )
        await conn.commit()
