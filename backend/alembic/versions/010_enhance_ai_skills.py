"""Enhance ai_skills with preprocessing, postprocessing, few-shot, schema, type, tags.

Revision ID: 010
Revises: 009
Create Date: 2026-03-15
"""
import json
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "010"
down_revision: Union[str, None] = "009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Skill enhancements to apply by id
SKILL_UPDATES = {
    1: {  # Trading Report Analyzer
        "skill_type": "multi_step",
        "preprocessing": json.dumps({"inject_date": True, "format": "json_pretty"}),
        "few_shot_examples": json.dumps([
            {
                "input": '[{"symbol":"AAPL","status":"active","unrealized_pnl":-5.0}]',
                "output": "## P&L: -$5.00\n- AAPL: -$5.00 📉 (active)",
            }
        ]),
        "tags": json.dumps(["trading", "finance", "daily"]),
    },
    2: {  # Fiscal Categorizer
        "skill_type": "classifier",
        "output_schema": json.dumps({
            "type": "object",
            "properties": {
                "categorie_id": {"type": "string"},
                "type": {"type": "string", "enum": ["fixe", "variable", "revenu", "epargne"]},
                "deductible": {"type": "string"},
            },
            "required": ["categorie_id", "type", "deductible"],
        }),
        "few_shot_examples": json.dumps([
            {
                "input": "HYDRO-QUEBEC -125.43 2026-01-15",
                "output": '{"categorie_id":"hydro","type":"fixe","deductible":"location_bureau"}',
            },
            {
                "input": "ANTHROPIC -20.00 2026-02-01",
                "output": '{"categorie_id":"logiciel","type":"variable","deductible":"oui_100pct"}',
            },
        ]),
        "tags": json.dumps(["fiscal", "categorization", "T776"]),
    },
    3: {  # Email Summarizer
        "skill_type": "extractor",
        "preprocessing": json.dumps({"truncate": 8000}),
        "postprocessing": json.dumps({"strip_markdown": False}),
        "tags": json.dumps(["email", "summarization"]),
    },
    4: {  # Log Anomaly Detector
        "skill_type": "classifier",
        "preprocessing": json.dumps({"truncate": 10000, "inject_date": True}),
        "postprocessing": json.dumps({"extract_json": False}),
        "few_shot_examples": json.dumps([
            {
                "input": "Mar 15 ERROR connection refused port 5432",
                "output": "CRITICAL: Database connection failure on port 5432. Verify PostgreSQL service status.",
            }
        ]),
        "tags": json.dumps(["monitoring", "logs", "sre"]),
    },
    5: {  # Daily Briefing
        "skill_type": "multi_step",
        "preprocessing": json.dumps({"inject_date": True, "format": "text"}),
        "tags": json.dumps(["daily", "briefing", "personal"]),
    },
    6: {  # Home Automation Reporter
        "skill_type": "extractor",
        "preprocessing": json.dumps({"inject_date": True, "format": "json_pretty"}),
        "tags": json.dumps(["domotique", "hubitat", "monitoring"]),
    },
}


def _column_exists(table_name: str, column_name: str) -> bool:
    conn = op.get_bind()
    result = conn.execute(
        sa.text(f"PRAGMA table_info({table_name})")
    )
    return any(row[1] == column_name for row in result)


def upgrade() -> None:
    # Add new columns to ai_skills
    new_cols = [
        ("preprocessing", sa.Text, {}),
        ("postprocessing", sa.Text, {}),
        ("few_shot_examples", sa.Text, {}),
        ("output_schema", sa.Text, {}),
        ("tags", sa.Text, {}),
    ]
    for col_name, col_type, kw in new_cols:
        if not _column_exists("ai_skills", col_name):
            op.add_column(
                "ai_skills",
                sa.Column(col_name, col_type, nullable=True),
            )
    if not _column_exists("ai_skills", "skill_type"):
        op.add_column(
            "ai_skills",
            sa.Column(
                "skill_type",
                sa.String(30),
                nullable=False,
                server_default=sa.text("'prompt'"),
            ),
        )

    # Update existing skills with enhanced features
    conn = op.get_bind()
    for skill_id, updates in SKILL_UPDATES.items():
        set_clauses = ", ".join(f"{col} = :{col}" for col in updates)
        conn.execute(
            sa.text(f"UPDATE ai_skills SET {set_clauses} WHERE id = :id"),
            {**updates, "id": skill_id},
        )


def downgrade() -> None:
    op.drop_column("ai_skills", "tags")
    op.drop_column("ai_skills", "skill_type")
    op.drop_column("ai_skills", "output_schema")
    op.drop_column("ai_skills", "few_shot_examples")
    op.drop_column("ai_skills", "postprocessing")
    op.drop_column("ai_skills", "preprocessing")
