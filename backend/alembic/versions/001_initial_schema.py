"""Schema initial — capture les 11 tables existantes.

Revision ID: 001
Revises: None
Create Date: 2026-03-15

Sur une DB existante, exécuter: alembic stamp 001
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "projects",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(100), unique=True, nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("icon", sa.String(50), nullable=True),
        sa.Column("color", sa.String(20), nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.text("1")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "machines",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(100), unique=True, nullable=False),
        sa.Column("hostname", sa.String(100), nullable=False),
        sa.Column("ssh_user", sa.String(50), nullable=False, server_default=sa.text("'simon'")),
        sa.Column("ssh_port", sa.Integer, nullable=False, server_default=sa.text("22")),
        sa.Column("status", sa.String(20), nullable=False, server_default=sa.text("'unknown'")),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("os_info", sa.Text, nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.text("1")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "jobs",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("project_id", sa.Integer, sa.ForeignKey("projects.id"), nullable=True),
        sa.Column("machine_id", sa.Integer, sa.ForeignKey("machines.id"), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("job_type", sa.String(30), nullable=False),
        sa.Column("schedule", sa.Text, nullable=True),
        sa.Column("command", sa.Text, nullable=True),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default=sa.text("'unknown'")),
        sa.Column("is_managed", sa.Boolean, nullable=False, server_default=sa.text("0")),
        sa.Column("healthcheck_uuid", sa.String(36), nullable=True),
        sa.Column("last_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_exit_code", sa.Integer, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("machine_id", "name", "job_type", name="uq_jobs_machine_name_type"),
    )

    op.create_table(
        "sources",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("project_id", sa.Integer, sa.ForeignKey("projects.id"), nullable=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("source_type", sa.String(30), nullable=False),
        sa.Column("config", sa.Text, nullable=False, server_default=sa.text("'{}'")),
        sa.Column("ai_config", sa.Text, nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.text("1")),
        sa.Column("poll_schedule", sa.String(100), nullable=True),
        sa.Column("last_polled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "feed_items",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("source_id", sa.Integer, sa.ForeignKey("sources.id"), nullable=False),
        sa.Column("project_id", sa.Integer, sa.ForeignKey("projects.id"), nullable=True),
        sa.Column("title", sa.Text, nullable=True),
        sa.Column("content", sa.Text, nullable=True),
        sa.Column("url", sa.Text, nullable=True),
        sa.Column("author", sa.String(200), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("item_type", sa.String(30), nullable=False),
        sa.Column("content_hash", sa.String(64), unique=True, nullable=True),
        sa.Column("ai_summary", sa.Text, nullable=True),
        sa.Column("ai_metadata", sa.Text, nullable=True),
        sa.Column("is_read", sa.Boolean, nullable=False, server_default=sa.text("0")),
        sa.Column("is_starred", sa.Boolean, nullable=False, server_default=sa.text("0")),
        sa.Column("is_saved", sa.Boolean, nullable=False, server_default=sa.text("0")),
        sa.Column("is_duplicate", sa.Boolean, nullable=False, server_default=sa.text("0")),
        sa.Column("tags", sa.Text, nullable=True),
        sa.Column("raw_data", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_index("ix_feed_items_source_id", "feed_items", ["source_id"])
    op.create_index("ix_feed_items_project_id", "feed_items", ["project_id"])
    op.create_index("ix_feed_items_published_at", "feed_items", ["published_at"])
    op.create_index("ix_feed_items_is_read", "feed_items", ["is_read"])

    op.create_table(
        "auto_automations",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("project_id", sa.Integer, sa.ForeignKey("projects.id"), nullable=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("automation_type", sa.String(30), nullable=False),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.text("1")),
        sa.Column("schedule", sa.String(100), nullable=True),
        sa.Column("config", sa.Text, nullable=False, server_default=sa.text("'{}'")),
        sa.Column("ai_config", sa.Text, nullable=True),
        sa.Column("action_config", sa.Text, nullable=False, server_default=sa.text("'{}'")),
        sa.Column("last_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_result", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "automation_results",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("automation_id", sa.Integer, sa.ForeignKey("auto_automations.id"), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("input_data", sa.Text, nullable=True),
        sa.Column("ai_response", sa.Text, nullable=True),
        sa.Column("actions_executed", sa.Text, nullable=True),
        sa.Column("error", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )

    op.create_table(
        "execution_history",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("job_id", sa.Integer, sa.ForeignKey("jobs.id"), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("exit_code", sa.Integer, nullable=True),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("output", sa.Text, nullable=True),
        sa.Column("duration_seconds", sa.Float, nullable=True),
        sa.Column("triggered_by", sa.String(20), nullable=False, server_default=sa.text("'schedule'")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )

    op.create_table(
        "alert_rules",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("job_id", sa.Integer, sa.ForeignKey("jobs.id"), nullable=True),
        sa.Column("machine_id", sa.Integer, sa.ForeignKey("machines.id"), nullable=True),
        sa.Column("condition", sa.String(30), nullable=False),
        sa.Column("threshold_value", sa.String(50), nullable=True),
        sa.Column("notify_ntfy", sa.Boolean, nullable=False, server_default=sa.text("1")),
        sa.Column("notify_telegram", sa.Boolean, nullable=False, server_default=sa.text("0")),
        sa.Column("notify_github", sa.Boolean, nullable=False, server_default=sa.text("0")),
        sa.Column("notify_mqtt", sa.Boolean, nullable=False, server_default=sa.text("0")),
        sa.Column("cooldown_minutes", sa.Integer, nullable=False, server_default=sa.text("60")),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.text("1")),
        sa.Column("last_triggered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "alert_history",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("rule_id", sa.Integer, sa.ForeignKey("alert_rules.id"), nullable=True),
        sa.Column("job_id", sa.Integer, sa.ForeignKey("jobs.id"), nullable=True),
        sa.Column("machine_id", sa.Integer, sa.ForeignKey("machines.id"), nullable=True),
        sa.Column("severity", sa.String(20), nullable=False, server_default=sa.text("'warning'")),
        sa.Column("message", sa.Text, nullable=False),
        sa.Column("acknowledged", sa.Boolean, nullable=False, server_default=sa.text("0")),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("acknowledged_by", sa.String(100), nullable=True),
        sa.Column("channels_notified", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )

    op.create_table(
        "ai_skills",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(100), unique=True, nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("model", sa.String(100), nullable=False, server_default=sa.text("'claude-haiku-4-5-20251001'")),
        sa.Column("system_prompt", sa.Text, nullable=True),
        sa.Column("user_prompt_template", sa.Text, nullable=False),
        sa.Column("output_format", sa.String(20), nullable=False, server_default=sa.text("'text'")),
        sa.Column("max_tokens", sa.Integer, nullable=False, server_default=sa.text("1024")),
        sa.Column("temperature", sa.String(10), nullable=False, server_default=sa.text("'0.0'")),
        sa.Column("example_input", sa.Text, nullable=True),
        sa.Column("example_output", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("ai_skills")
    op.drop_table("alert_history")
    op.drop_table("alert_rules")
    op.drop_table("execution_history")
    op.drop_table("automation_results")
    op.drop_table("auto_automations")
    op.drop_index("ix_feed_items_is_read", table_name="feed_items")
    op.drop_index("ix_feed_items_published_at", table_name="feed_items")
    op.drop_index("ix_feed_items_project_id", table_name="feed_items")
    op.drop_index("ix_feed_items_source_id", table_name="feed_items")
    op.drop_table("feed_items")
    op.drop_table("sources")
    op.drop_table("jobs")
    op.drop_table("machines")
    op.drop_table("projects")
