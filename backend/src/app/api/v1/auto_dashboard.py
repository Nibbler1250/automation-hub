"""Automation Hub - Dashboard summary API endpoint."""

import json as _json
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncConnection

from app.api.deps import get_tenant_conn
from app.core.response import api_response
from app.services import (
    project_service,
    machine_service,
    job_service,
    source_service,
    feed_service,
    automation_service,
    alert_service,
)

router = APIRouter(prefix="/auto/dashboard", tags=["auto-dashboard"])


# Critical services to highlight on the dashboard (by name substring match).
# Override this list with your own service names — these are placeholders.
CRITICAL_SERVICES: list[str] = [
    "nodered",
    "node-red",
]


@router.get("/summary", response_model=dict[str, Any])
async def get_dashboard_summary(
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> dict[str, Any]:
    """Get a comprehensive dashboard summary with machines, critical jobs, and alerts."""
    projects = await project_service.get_projects(conn)
    machines_list = await machine_service.get_machines(conn)
    all_jobs = await job_service.get_jobs(conn)
    sources = await source_service.get_sources(conn)
    automations = await automation_service.get_automations(conn)
    rules = await alert_service.get_alert_rules(conn)
    recent_alerts = await alert_service.get_alert_history(conn, limit=10)
    recent_feed = await feed_service.get_feed_items(conn, limit=5)

    # Count jobs by status
    job_status_counts: dict[str, int] = {}
    failed_jobs: list[dict[str, Any]] = []
    for job in all_jobs:
        s = job.get("status", "unknown")
        job_status_counts[s] = job_status_counts.get(s, 0) + 1
        if s in ("failed", "dead"):
            failed_jobs.append(job)

    # Build machine panels with their critical jobs
    machine_panels: list[dict[str, Any]] = []
    for machine in machines_list:
        machine_jobs = [j for j in all_jobs if j.get("machine_id") == machine["id"]]
        critical = []
        other_count = 0
        for job in machine_jobs:
            name = job.get("name", "")
            is_critical = any(cs in name.lower() for cs in CRITICAL_SERVICES)
            if is_critical:
                critical.append({
                    "id": job["id"],
                    "name": job["name"],
                    "status": job.get("status", "unknown"),
                    "job_type": job.get("job_type", ""),
                    "last_run_at": job.get("last_run_at"),
                    "last_exit_code": job.get("last_exit_code"),
                })
            else:
                other_count += 1

        # Sort critical jobs: failed first, then by name
        critical.sort(key=lambda j: (0 if j["status"] in ("failed", "dead") else 1, j["name"]))

        machine_panels.append({
            "id": machine["id"],
            "name": machine["name"],
            "hostname": machine["hostname"],
            "status": machine.get("status", "unknown"),
            "last_seen_at": machine.get("last_seen_at"),
            "os_info": machine.get("os_info"),
            "critical_jobs": critical,
            "total_jobs": len(machine_jobs),
            "other_jobs_count": other_count,
            "failed_count": sum(1 for j in machine_jobs if j.get("status") in ("failed", "dead")),
        })

    # Unacked alerts count
    unacked = sum(1 for a in recent_alerts if not a.get("acknowledged"))

    # Build automation panels with last result
    automation_panels: list[dict[str, Any]] = []
    for auto in automations:
        config = auto.get("config", {})
        if isinstance(config, str):
            try:
                config = _json.loads(config)
            except Exception:
                config = {}
        last_result = auto.get("last_result", {})
        if isinstance(last_result, str):
            try:
                last_result = _json.loads(last_result)
            except Exception:
                last_result = {}

        # Determine last run status
        last_status = "unknown"
        last_detail = ""
        if last_result:
            last_status = last_result.get("status", "success")
            # For github_issues type, show issue count
            if config.get("type") == "github_issues":
                issues_count = last_result.get("issues_count", 0)
                last_detail = f"{issues_count} issue(s) ouvertes"
            elif last_result.get("error"):
                last_detail = str(last_result["error"])[:80]

        # Get recent results for this automation
        results = await automation_service.get_automation_results(
            conn, auto["id"], limit=5
        )

        automation_panels.append({
            "id": auto["id"],
            "project_id": auto.get("project_id"),
            "name": auto["name"],
            "automation_type": auto.get("automation_type", "custom"),
            "schedule": auto.get("schedule"),
            "is_active": auto.get("is_active", False),
            "last_run_at": auto.get("last_run_at"),
            "last_status": last_status,
            "last_detail": last_detail,
            "config_type": config.get("type", ""),
            "config_repo": config.get("repo", ""),
            "recent_results": [
                {
                    "id": r["id"],
                    "status": r.get("status", "unknown"),
                    "started_at": r.get("started_at"),
                    "error": r.get("error"),
                }
                for r in results
            ],
        })

    summary = {
        "stats": {
            "machines_online": sum(1 for m in machines_list if m.get("status") == "online"),
            "machines_total": len(machines_list),
            "jobs_running": job_status_counts.get("running", 0),
            "jobs_failed": sum(job_status_counts.get(s, 0) for s in ("failed", "dead")),
            "jobs_total": len(all_jobs),
            "sources_active": sum(1 for s in sources if s.get("is_active")),
            "automations_active": sum(1 for a in automations if a.get("is_active")),
            "alerts_unacked": unacked,
            "feed_unread": len([f for f in recent_feed if not f.get("is_read")]),
        },
        "machines": machine_panels,
        "automations": automation_panels,
        "failed_jobs": failed_jobs[:10],
        "recent_alerts": recent_alerts[:10],
        "projects": [
            {
                "id": p["id"],
                "name": p["name"],
                "icon": p.get("icon"),
                "color": p.get("color"),
            }
            for p in projects
        ],
        "services_docker": [
            {"name": "Healthchecks", "url": "http://localhost:8001"},
            {"name": "Miniflux", "url": "http://localhost:8002"},
            {"name": "ntfy", "url": "http://localhost:8003"},
        ],
    }
    return api_response(summary)


@router.get("/tree", response_model=dict[str, Any])
async def get_dashboard_tree(
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> dict[str, Any]:
    """Arbre hiérarchique machines→jobs + automations + sources + alertes."""
    machines = await machine_service.get_machines(conn)
    all_jobs = await job_service.get_jobs(conn)
    automations = await automation_service.get_automations(conn)
    sources = await source_service.get_sources(conn)
    alerts = await alert_service.get_alert_history(conn, limit=20)

    tree: list[dict[str, Any]] = []

    # Machines branch
    machine_nodes: list[dict[str, Any]] = []
    for m in machines:
        machine_jobs = [
            {
                "id": j["id"],
                "name": j["name"],
                "status": j.get("status", "unknown"),
                "job_type": j.get("job_type", ""),
            }
            for j in all_jobs
            if j.get("machine_id") == m["id"]
        ]
        machine_nodes.append({
            "id": m["id"],
            "name": m["name"],
            "type": "machine",
            "status": m.get("status", "unknown"),
            "children": machine_jobs,
        })
    tree.append({"label": "Machines", "type": "group", "children": machine_nodes})

    # Automations branch
    auto_nodes = [
        {
            "id": a["id"],
            "name": a["name"],
            "type": "automation",
            "status": "active" if a.get("is_active") else "inactive",
        }
        for a in automations
    ]
    tree.append({"label": "Automations", "type": "group", "children": auto_nodes})

    # Sources branch
    source_nodes = [
        {
            "id": s["id"],
            "name": s["name"],
            "type": "source",
            "status": "active" if s.get("is_active") else "inactive",
        }
        for s in sources
    ]
    tree.append({"label": "Sources", "type": "group", "children": source_nodes})

    # Alerts branch
    unacked = [a for a in alerts if not a.get("acknowledged")]
    alert_nodes = [
        {
            "id": a["id"],
            "message": a.get("message", "")[:60],
            "type": "alert",
            "severity": a.get("severity", "info"),
        }
        for a in unacked[:10]
    ]
    tree.append({
        "label": f"Alertes ({len(unacked)})",
        "type": "group",
        "children": alert_nodes,
    })

    return api_response(tree)


@router.get("/sessions", response_model=dict[str, Any])
async def get_sessions() -> dict[str, Any]:
    """État des services background (SSH collector, source scheduler, automation engine)."""
    from app.services.ssh_collector import get_ssh_collector
    from app.services.source_scheduler import get_source_scheduler
    from app.services.automation_engine import get_automation_engine

    ssh = get_ssh_collector()
    src = get_source_scheduler()
    eng = get_automation_engine()

    sessions = [
        {
            "name": "SSH Collector",
            "status": "running" if getattr(ssh, "_running", False) else "stopped",
            "last_run": str(ssh._last_run) if getattr(ssh, "_last_run", None) else None,
        },
        {
            "name": "Source Scheduler",
            "status": "running" if getattr(src, "_running", False) else "stopped",
            "last_run": str(src._last_run) if getattr(src, "_last_run", None) else None,
        },
        {
            "name": "Automation Engine",
            "status": "running" if getattr(eng, "_running", False) else "stopped",
            "last_run": str(eng._last_run) if getattr(eng, "_last_run", None) else None,
        },
    ]
    return api_response(sessions)
