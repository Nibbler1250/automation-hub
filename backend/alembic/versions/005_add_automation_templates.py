"""Ajoute la table automation_templates avec seed data.

Revision ID: 005
Revises: 003
Create Date: 2026-03-15
"""
import json
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "005"
down_revision: Union[str, None] = "003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TEMPLATES = [
    # Monitoring
    {"name": "Machine Health Check", "description": "Vérifie CPU/MEM/Disk de toutes les machines, alerte si seuil dépassé", "category": "monitoring", "icon": "💓", "automation_type": "condition_action", "default_schedule": "*/5 * * * *", "default_config": {"check_cpu": True, "check_mem": True, "check_disk": True, "cpu_threshold": 90, "mem_threshold": 85, "disk_threshold": 80}, "difficulty": "easy", "required_services": ["ssh"]},
    {"name": "Service Watchdog", "description": "Vérifie que les services critiques tournent, restart auto si down", "category": "monitoring", "icon": "🐕", "automation_type": "condition_action", "default_schedule": "*/2 * * * *", "default_config": {"services": [], "auto_restart": True}, "difficulty": "medium", "required_services": ["ssh"]},
    {"name": "Disk Space Monitor", "description": "Alerte si disk > 80%, nettoie logs/tmp si > 90%", "category": "monitoring", "icon": "💾", "automation_type": "condition_action", "default_schedule": "0 */6 * * *", "default_config": {"warn_threshold": 80, "critical_threshold": 90, "auto_clean": True}, "difficulty": "easy", "required_services": ["ssh"]},
    {"name": "Uptime Pinger", "description": "Ping HTTP les services web, alerte si down > 2min", "category": "monitoring", "icon": "📡", "automation_type": "condition_action", "default_schedule": "*/1 * * * *", "default_config": {"urls": [], "timeout_seconds": 10}, "difficulty": "easy", "required_services": []},
    # Communication
    {"name": "Email Digest", "description": "Résumé quotidien des emails importants via Claude AI", "category": "communication", "icon": "📧", "automation_type": "email_check", "default_schedule": "0 8 * * *", "default_config": {"provider": "gmail", "max_emails": 20, "summarize": True}, "difficulty": "medium", "required_services": ["claude_api"]},
    {"name": "GitHub Notifications", "description": "Poll les notifications GitHub, résumé des PR/issues", "category": "communication", "icon": "🐙", "automation_type": "feed_digest", "default_schedule": "*/30 * * * *", "default_config": {"repo": "", "types": ["issues", "pulls"]}, "difficulty": "easy", "required_services": []},
    {"name": "Telegram Alert Forwarder", "description": "Forward les alertes critiques vers Telegram", "category": "communication", "icon": "📱", "automation_type": "condition_action", "default_schedule": None, "default_config": {"severity_filter": ["critical", "error"], "chat_id": ""}, "difficulty": "easy", "required_services": ["telegram"]},
    {"name": "Daily Briefing", "description": "Briefing matinal: alertes + feed résumé par IA", "category": "communication", "icon": "☀️", "automation_type": "feed_digest", "default_schedule": "0 7 * * 1-5", "default_config": {"include_weather": False, "include_alerts": True, "include_feed": True, "max_items": 10}, "difficulty": "medium", "required_services": ["claude_api"]},
    # Data
    {"name": "RSS Feed Monitor", "description": "Collecte et résume les nouveaux articles RSS", "category": "data", "icon": "📰", "automation_type": "feed_digest", "default_schedule": "0 */2 * * *", "default_config": {"feeds": [], "max_items": 20}, "difficulty": "easy", "required_services": []},
    {"name": "Miniflux Sync", "description": "Sync les articles Miniflux non-lus", "category": "data", "icon": "📖", "automation_type": "feed_digest", "default_schedule": "*/15 * * * *", "default_config": {"miniflux_url": "http://localhost:8002", "category_filter": []}, "difficulty": "easy", "required_services": ["miniflux"]},
    {"name": "Database Backup", "description": "Backup SQLite vers remote (SCP)", "category": "data", "icon": "💿", "automation_type": "custom", "default_schedule": "0 2 * * *", "default_config": {"source_db": "automation_hub.db", "destination": ""}, "difficulty": "medium", "required_services": ["ssh"]},
    # AI
    {"name": "Smart Email Parser", "description": "Parse les emails avec Claude, extrait actions/dates/montants", "category": "ai", "icon": "🧠", "automation_type": "email_parse", "default_schedule": "*/10 * * * *", "default_config": {"extract_actions": True, "extract_dates": True, "extract_amounts": True}, "difficulty": "advanced", "required_services": ["claude_api"]},
    {"name": "Feed AI Summarizer", "description": "Résumé IA des 20 derniers feed items non-lus", "category": "ai", "icon": "✨", "automation_type": "feed_digest", "default_schedule": "0 */4 * * *", "default_config": {"max_items": 20, "summary_length": "short"}, "difficulty": "medium", "required_services": ["claude_api"]},
    {"name": "Log Anomaly Detector", "description": "Analyse les logs des services avec Claude, détecte anomalies", "category": "ai", "icon": "🔍", "automation_type": "custom", "default_schedule": "*/30 * * * *", "default_config": {"log_lines": 100, "services": []}, "difficulty": "advanced", "required_services": ["ssh", "claude_api"]},
    # DevOps
    {"name": "Git Repo Monitor", "description": "Surveille les commits/PR sur les repos configurés", "category": "devops", "icon": "🔀", "automation_type": "feed_digest", "default_schedule": "*/15 * * * *", "default_config": {"repos": [], "track_commits": True, "track_prs": True}, "difficulty": "easy", "required_services": []},
    {"name": "Cron Job Auditor", "description": "Rapport hebdo: jobs échoués, jobs jamais exécutés", "category": "devops", "icon": "📋", "automation_type": "custom", "default_schedule": "0 9 * * 1", "default_config": {"include_failed": True, "include_stale": True, "stale_days": 7}, "difficulty": "easy", "required_services": []},
    # Sécurité
    {"name": "SSH Login Monitor", "description": "Détecte les connexions SSH inhabituelles via auth.log", "category": "security", "icon": "🔐", "automation_type": "condition_action", "default_schedule": "*/5 * * * *", "default_config": {"log_file": "/var/log/auth.log", "alert_on_unknown_ip": True}, "difficulty": "medium", "required_services": ["ssh"]},
    {"name": "Firewall Status", "description": "Vérifie UFW status sur toutes les machines", "category": "security", "icon": "🛡️", "automation_type": "custom", "default_schedule": "0 */6 * * *", "default_config": {"expected_status": "active"}, "difficulty": "easy", "required_services": ["ssh"]},
    {"name": "Failed Login Detector", "description": "Alerte si > 5 tentatives de login échouées", "category": "security", "icon": "🚨", "automation_type": "condition_action", "default_schedule": "*/10 * * * *", "default_config": {"threshold": 5, "time_window_minutes": 30}, "difficulty": "medium", "required_services": ["ssh"]},
]


def upgrade() -> None:
    op.create_table(
        "automation_templates",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("category", sa.String(50), nullable=False),
        sa.Column("icon", sa.String(50), nullable=True),
        sa.Column("automation_type", sa.String(30), nullable=False),
        sa.Column("default_config", sa.Text, nullable=False, server_default=sa.text("'{}'")),
        sa.Column("default_ai_config", sa.Text, nullable=True),
        sa.Column("default_action_config", sa.Text, nullable=False, server_default=sa.text("'{}'")),
        sa.Column("default_schedule", sa.String(100), nullable=True),
        sa.Column("required_services", sa.Text, nullable=True),
        sa.Column("difficulty", sa.String(20), nullable=False, server_default=sa.text("'easy'")),
        sa.Column("is_builtin", sa.Boolean, nullable=False, server_default=sa.text("1")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )

    # Seed built-in templates
    conn = op.get_bind()
    for t in TEMPLATES:
        conn.execute(
            sa.text(
                "INSERT INTO automation_templates "
                "(name, description, category, icon, automation_type, "
                "default_config, default_schedule, required_services, difficulty) "
                "VALUES (:name, :desc, :cat, :icon, :type, :config, :sched, :services, :diff)"
            ),
            {
                "name": t["name"],
                "desc": t["description"],
                "cat": t["category"],
                "icon": t["icon"],
                "type": t["automation_type"],
                "config": json.dumps(t["default_config"]),
                "sched": t.get("default_schedule"),
                "services": json.dumps(t.get("required_services", [])),
                "diff": t["difficulty"],
            },
        )


def downgrade() -> None:
    op.drop_table("automation_templates")
