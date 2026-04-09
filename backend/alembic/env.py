"""Alembic environment configuration pour migrations async SQLite."""

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import get_settings
from app.db.database import metadata

# Importer tous les modèles pour que metadata les connaisse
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
from app.models import connectors  # noqa: F401
from app.models import automation_pipelines  # noqa: F401
from app.models import fiscal  # noqa: F401

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = metadata

settings = get_settings()
config.set_main_option("sqlalchemy.url", settings.database_url)


def run_migrations_offline() -> None:
    """Migrations en mode offline (génère le SQL sans connexion)."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,  # Requis pour SQLite ALTER TABLE
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection) -> None:
    """Exécute les migrations avec une connexion synchrone."""
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        render_as_batch=True,  # Requis pour SQLite ALTER TABLE
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    """Migrations en mode online avec async engine."""
    connectable = create_async_engine(
        settings.database_url,
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
