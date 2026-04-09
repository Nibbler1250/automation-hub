"""Database connection and session management using SQLAlchemy Core."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from sqlalchemy import MetaData
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine

from app.core.config import get_settings

# Naming convention for constraints (Alembic compatibility)
convention = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

metadata = MetaData(naming_convention=convention)

# Engine singleton
_engine: AsyncEngine | None = None


def get_engine() -> AsyncEngine:
    """Get or create the database engine."""
    global _engine
    if _engine is None:
        settings = get_settings()
        _engine = create_async_engine(
            settings.database_url,
            echo=settings.debug,
            pool_pre_ping=True,
        )
    return _engine


async def dispose_engine() -> None:
    """Dispose the database engine."""
    global _engine
    if _engine is not None:
        await _engine.dispose()
        _engine = None


@asynccontextmanager
async def get_connection() -> AsyncGenerator[AsyncConnection, None]:
    """Get a database connection from the pool."""
    engine = get_engine()
    async with engine.connect() as conn:
        yield conn


async def init_db() -> None:
    """Initialize database tables."""
    # Import models to register them with metadata
    from app.models import ai_skills  # noqa: F401
    from app.models import alert_rules  # noqa: F401
    from app.models import auto_automations  # noqa: F401
    from app.models import execution_history  # noqa: F401
    from app.models import feed_items  # noqa: F401
    from app.models import jobs  # noqa: F401
    from app.models import machines  # noqa: F401
    from app.models import projects  # noqa: F401
    from app.models import sources  # noqa: F401
    from app.models import users  # noqa: F401
    from app.models import organizations  # noqa: F401
    from app.models import audit_logs  # noqa: F401
    from app.models import automation_templates  # noqa: F401
    from app.models import automation_pipelines  # noqa: F401
    from app.models import connectors  # noqa: F401
    from app.models import fiscal  # noqa: F401
    from app.models import automation_variables  # noqa: F401

    settings = get_settings()
    if settings.environment == "development":
        # Dev: create_all for quick iteration
        engine = get_engine()
        async with engine.begin() as conn:
            await conn.run_sync(metadata.create_all)
