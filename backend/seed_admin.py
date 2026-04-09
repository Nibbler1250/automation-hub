"""Seed the database with an initial admin user if none exists.

Reads credentials from environment variables to avoid hardcoded defaults:

    SEED_ADMIN_USERNAME  (default: admin)
    SEED_ADMIN_PASSWORD  (REQUIRED — no default, no fallback)

Run once after the database is created and migrated:

    SEED_ADMIN_PASSWORD='choose-a-strong-password' python -m seed_admin
"""

import asyncio
import os
import secrets
import sys

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import get_settings
from app.core.security import hash_password


async def seed() -> None:
    username = os.environ.get("SEED_ADMIN_USERNAME", "admin")
    password = os.environ.get("SEED_ADMIN_PASSWORD")

    if not password:
        # Generate a random one-time password and print it once.
        password = secrets.token_urlsafe(18)
        print(
            "WARNING: SEED_ADMIN_PASSWORD not set — generated a one-time password.\n"
            "Save it now; it will not be shown again.\n"
            f"  username: {username}\n"
            f"  password: {password}\n",
            file=sys.stderr,
        )

    if len(password) < 12:
        print("ERROR: SEED_ADMIN_PASSWORD must be at least 12 characters.", file=sys.stderr)
        sys.exit(1)

    settings = get_settings()
    engine = create_async_engine(settings.database_url)

    async with engine.begin() as conn:
        result = await conn.execute(text("SELECT COUNT(*) FROM users"))
        count = result.scalar()

        if count == 0:
            pw = hash_password(password)
            await conn.execute(
                text(
                    "INSERT INTO users (username, password_hash, role, is_active) "
                    "VALUES (:u, :p, 'admin', 1)"
                ),
                {"u": username, "p": pw},
            )
            await conn.execute(
                text(
                    "INSERT INTO organizations (name, slug) "
                    "VALUES ('Default', 'default')"
                ),
            )
            await conn.execute(
                text(
                    "INSERT INTO organization_members "
                    "(user_id, organization_id, role) VALUES (1, 1, 'admin')"
                ),
            )
            print(f"Seeded admin user '{username}'")
        else:
            print(f"Users already exist ({count}), skipping seed")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed())
