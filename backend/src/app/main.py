"""FastAPI application entry point."""

import asyncio
import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.response import api_response
from app.db.database import dispose_engine, init_db

logger = logging.getLogger(__name__)

from app.api.v1 import auth as auth_router
from app.api.v1 import auto_audit as auto_audit_router
from app.api.v1 import auto_alerts as auto_alerts_router
from app.api.v1 import auto_automations as auto_automations_router
from app.api.v1 import auto_dashboard as auto_dashboard_router
from app.api.v1 import auto_feed as auto_feed_router
from app.api.v1 import auto_jobs as auto_jobs_router
from app.api.v1 import auto_machines as auto_machines_router
from app.api.v1 import auto_projects as auto_projects_router
from app.api.v1 import auto_services as auto_services_router
from app.api.v1 import auto_skills as auto_skills_router
from app.api.v1 import auto_sources as auto_sources_router
from app.api.v1 import auto_webhooks as auto_webhooks_router
from app.api.v1 import auto_connectors as auto_connectors_router
from app.api.v1 import auto_workflows as auto_workflows_router
from app.api.v1 import auto_pipelines as auto_pipelines_router
from app.api.v1 import auto_fiscal as auto_fiscal_router
from app.api.v1 import auto_variables as auto_variables_router
from app.api.v1 import auto_subscriptions as auto_subscriptions_router
from app.services.ssh_collector import get_ssh_collector
from app.services.source_scheduler import get_source_scheduler
from app.services.automation_engine import get_automation_engine

settings = get_settings()

# Background tasks
_ssh_collector_task: asyncio.Task | None = None
_source_scheduler_task: asyncio.Task | None = None
_automation_engine_task: asyncio.Task | None = None


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan handler."""
    global _ssh_collector_task, _source_scheduler_task, _automation_engine_task

    # Startup — vérifications de sécurité
    if settings.environment != "development":
        if settings.jwt_secret_key == "CHANGE-ME-IN-PRODUCTION":
            raise RuntimeError(
                "FATAL: JWT_SECRET_KEY doit être configuré en "
                f"environnement {settings.environment}"
            )

    await init_db()

    # Start background tasks
    ssh_collector = get_ssh_collector()
    _ssh_collector_task = asyncio.create_task(ssh_collector.start())

    source_scheduler = get_source_scheduler()
    _source_scheduler_task = asyncio.create_task(source_scheduler.start())

    automation_engine = get_automation_engine()
    _automation_engine_task = asyncio.create_task(automation_engine.start())

    yield

    # Shutdown
    for task in [_ssh_collector_task, _source_scheduler_task, _automation_engine_task]:
        if task:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

    await dispose_engine()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan,
    docs_url="/api/docs" if settings.debug else None,
    redoc_url="/api/redoc" if settings.debug else None,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Audit middleware — log POST/PATCH/PUT/DELETE
from app.middleware.audit import AuditMiddleware  # noqa: E402
app.add_middleware(AuditMiddleware)

# Include routers (all auto_* routers already have /auto/ prefix)
app.include_router(auth_router.router, prefix=settings.api_v1_prefix)
app.include_router(auto_audit_router.router, prefix=settings.api_v1_prefix)
app.include_router(auto_projects_router.router, prefix=settings.api_v1_prefix)
app.include_router(auto_machines_router.router, prefix=settings.api_v1_prefix)
app.include_router(auto_jobs_router.router, prefix=settings.api_v1_prefix)
app.include_router(auto_sources_router.router, prefix=settings.api_v1_prefix)
app.include_router(auto_feed_router.router, prefix=settings.api_v1_prefix)
app.include_router(auto_automations_router.router, prefix=settings.api_v1_prefix)
app.include_router(auto_skills_router.router, prefix=settings.api_v1_prefix)
app.include_router(auto_alerts_router.router, prefix=settings.api_v1_prefix)
app.include_router(auto_dashboard_router.router, prefix=settings.api_v1_prefix)
app.include_router(auto_webhooks_router.router, prefix=settings.api_v1_prefix)
app.include_router(auto_services_router.router, prefix=settings.api_v1_prefix)
app.include_router(auto_workflows_router.router, prefix=settings.api_v1_prefix)
app.include_router(auto_connectors_router.router, prefix=settings.api_v1_prefix)
app.include_router(auto_pipelines_router.router, prefix=settings.api_v1_prefix)
app.include_router(auto_fiscal_router.router, prefix=settings.api_v1_prefix)
app.include_router(auto_variables_router.router, prefix=settings.api_v1_prefix)
app.include_router(auto_subscriptions_router.router, prefix=settings.api_v1_prefix)


@app.get("/api/health")
async def health_check() -> dict[str, Any]:
    """Health check endpoint."""
    return api_response(
        {
            "status": "healthy",
            "version": settings.app_version,
            "environment": settings.environment,
        }
    )
