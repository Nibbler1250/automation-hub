"""Ajoute users, organizations et organization_id sur toutes les tables.

Revision ID: 002
Revises: 001
Create Date: 2026-03-15
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Tables existantes qui reçoivent organization_id
TENANT_TABLES = [
    "projects",
    "machines",
    "jobs",
    "sources",
    "feed_items",
    "auto_automations",
    "automation_results",
    "execution_history",
    "alert_rules",
    "alert_history",
    "ai_skills",
]


def _table_exists(table_name: str) -> bool:
    """Vérifie si une table existe dans SQLite."""
    conn = op.get_bind()
    result = conn.execute(
        sa.text(
            "SELECT count(*) FROM sqlite_master "
            "WHERE type='table' AND name=:name"
        ),
        {"name": table_name},
    )
    return result.scalar() > 0


def _column_exists(table_name: str, column_name: str) -> bool:
    """Vérifie si une colonne existe dans une table SQLite."""
    conn = op.get_bind()
    result = conn.execute(sa.text(f"PRAGMA table_info({table_name})"))
    return any(row[1] == column_name for row in result)


def upgrade() -> None:
    # --- Nouvelles tables (idempotent) ---
    if not _table_exists("users"):
        op.create_table(
            "users",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("username", sa.String(50), unique=True, nullable=False),
        sa.Column("email", sa.String(200), unique=True, nullable=False),
        sa.Column("password_hash", sa.String(200), nullable=False),
        sa.Column("display_name", sa.String(100), nullable=True),
        sa.Column(
            "is_active",
            sa.Boolean,
            nullable=False,
            server_default=sa.text("1"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    )

    if not _table_exists("organizations"):
        op.create_table(
            "organizations",
            sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
            sa.Column("name", sa.String(100), nullable=False),
            sa.Column("slug", sa.String(100), unique=True, nullable=False),
            sa.Column(
                "settings",
                sa.Text,
                nullable=False,
                server_default=sa.text("'{}'"),
            ),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("CURRENT_TIMESTAMP"),
            ),
        )

    if not _table_exists("organization_members"):
        op.create_table(
            "organization_members",
            sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
            sa.Column(
                "user_id",
                sa.Integer,
                sa.ForeignKey("users.id"),
                nullable=False,
            ),
            sa.Column(
                "organization_id",
                sa.Integer,
                sa.ForeignKey("organizations.id"),
                nullable=False,
            ),
            sa.Column(
                "role",
                sa.String(20),
                nullable=False,
                server_default=sa.text("'viewer'"),
            ),
            sa.UniqueConstraint(
                "user_id",
                "organization_id",
                name="uq_org_members_user_org",
            ),
        )

    # --- Ajouter organization_id aux tables existantes (batch pour SQLite) ---
    for table_name in TENANT_TABLES:
        if not _column_exists(table_name, "organization_id"):
            with op.batch_alter_table(table_name) as batch_op:
                batch_op.add_column(
                    sa.Column(
                        "organization_id",
                        sa.Integer,
                        nullable=True,
                    )
                )

    # --- Seed : org par défaut + admin (idempotent) ---
    conn = op.get_bind()

    # Org par défaut
    existing_org = conn.execute(
        sa.text("SELECT id FROM organizations WHERE slug = 'default'")
    ).fetchone()
    if not existing_org:
        op.execute(
            sa.text(
                "INSERT INTO organizations (id, name, slug) "
                "VALUES (1, 'Default', 'default')"
            )
        )

    # Admin user
    existing_admin = conn.execute(
        sa.text("SELECT id FROM users WHERE username = 'admin'")
    ).fetchone()
    admin_hash = (
        "$2b$12$kneGZhZaFTx9Hk12Jcfn7."
        "7KeGusd87N1lARRQVSO94jqZfMlEC5i"
    )
    if not existing_admin:
        op.execute(
            sa.text(
                "INSERT INTO users (id, username, email, password_hash, "
                "display_name) VALUES "
                "(1, 'admin', 'admin@localhost', :hash, 'Administrateur')"
            ).bindparams(hash=admin_hash)
        )

    # Lier admin à l'org par défaut
    existing_member = conn.execute(
        sa.text(
            "SELECT id FROM organization_members "
            "WHERE user_id = 1 AND organization_id = 1"
        )
    ).fetchone()
    if not existing_member:
        op.execute(
            sa.text(
                "INSERT INTO organization_members "
                "(user_id, organization_id, role) "
                "VALUES (1, 1, 'admin')"
            )
        )

    # --- Backfill organization_id = 1 sur les données existantes ---
    for table_name in TENANT_TABLES:
        op.execute(
            sa.text(
                f"UPDATE {table_name} SET organization_id = 1 "
                f"WHERE organization_id IS NULL"
            )
        )


def downgrade() -> None:
    # Retirer organization_id des tables existantes
    for table_name in reversed(TENANT_TABLES):
        with op.batch_alter_table(table_name) as batch_op:
            batch_op.drop_column("organization_id")

    op.drop_table("organization_members")
    op.drop_table("organizations")
    op.drop_table("users")
