"""Ajoute les tables fiscal_transactions, fiscal_factures, fiscal_config.

Revision ID: 008
Revises: 007
Create Date: 2026-03-15
"""
import json
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "008"
down_revision: Union[str, None] = "007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

DEFAULT_CATEGORIES = [
    {"id": "hypotheque", "nom": "Hypotheque", "patterns": ["TF 0194", "MORTGAGE", "BMO MORTGAGE"], "type": "fixe", "deductible": "location_bureau"},
    {"id": "hydro", "nom": "Hydro-Quebec", "patterns": ["HYDRO-QUEBEC", "HYDROQUEBEC"], "type": "fixe", "deductible": "location_bureau"},
    {"id": "telus", "nom": "Telus", "patterns": ["TELUS MOBILITY", "TELUS COMMUNICATIONS"], "type": "fixe", "deductible": "bureau_only"},
    {"id": "assurance_intact", "nom": "Assurance Intact", "patterns": ["INTACT ASSUR"], "type": "fixe", "deductible": "location_bureau"},
    {"id": "epicerie", "nom": "Epicerie", "patterns": ["MAXI", "IGA", "SUPER C", "WALMART STORE", "METRO"], "type": "variable", "deductible": "non"},
    {"id": "restaurant", "nom": "Restaurants", "patterns": ["TIM HORTONS", "MCDONALD", "A&W", "SUBWAY"], "type": "variable", "deductible": "non"},
    {"id": "essence", "nom": "Essence", "patterns": ["SHELL", "ULTRAMAR", "PETRO", "ESSO"], "type": "variable", "deductible": "non"},
    {"id": "logiciel", "nom": "Logiciels", "patterns": ["ANTHROPIC", "GITHUB", "STRIPE", "OPENAI", "DIGITAL OCEAN"], "type": "variable", "deductible": "oui_100pct"},
    {"id": "reer", "nom": "REER", "patterns": ["QUESTRADE", "REER"], "type": "epargne", "deductible": "reer"},
    {"id": "loyer_recu", "nom": "Loyer recu", "patterns": ["MAXIME SERVANT"], "type": "revenu", "deductible": "n/a"},
    {"id": "paie", "nom": "Paie", "patterns": ["IRON ORE"], "type": "revenu", "deductible": "n/a"},
    {"id": "pharmacie", "nom": "Pharmacie", "patterns": ["JEAN COUTU", "PHARMAPRIX"], "type": "variable", "deductible": "medical"},
    {"id": "sante", "nom": "Sante", "patterns": ["CHIROPRAT", "DENTISTE", "OPTOMETR"], "type": "variable", "deductible": "medical"},
]

FISCAL_TEMPLATES = [
    {"name": "Mail Sorter", "description": "Detecte et categorise les emails (factures, newsletters, gouvernement)", "category": "communication", "icon": "📬", "automation_type": "custom", "default_schedule": "*/15 * * * *", "default_config": {"action": "sort_emails", "labels": True}, "difficulty": "medium", "required_services": ["gmail"]},
    {"name": "Fiscal Categorizer", "description": "Categorise une transaction avec les regles fiscales configurees", "category": "ai", "icon": "🧾", "automation_type": "custom", "default_schedule": None, "default_config": {"action": "fiscal_categorize"}, "difficulty": "easy", "required_services": []},
    {"name": "CSV Bank Import", "description": "Parse un CSV bancaire (BMO, Desjardins, RBC, TD) et insere les transactions", "category": "data", "icon": "🏦", "automation_type": "custom", "default_schedule": None, "default_config": {"action": "csv_import", "auto_detect_bank": True}, "difficulty": "easy", "required_services": []},
    {"name": "Fiscal Report Generator", "description": "Genere le rapport T776/T2125 pour une annee", "category": "ai", "icon": "📊", "automation_type": "custom", "default_schedule": "0 8 1 * *", "default_config": {"action": "fiscal_report"}, "difficulty": "easy", "required_services": []},
    {"name": "Budget Monitor", "description": "Alerte si depenses mensuelles depassent le budget", "category": "monitoring", "icon": "💰", "automation_type": "condition_action", "default_schedule": "0 20 * * *", "default_config": {"action": "budget_check", "threshold_pct": 90}, "difficulty": "easy", "required_services": []},
    {"name": "Invoice Due Date Tracker", "description": "Extrait les dates d'echeance des factures", "category": "communication", "icon": "📅", "automation_type": "custom", "default_schedule": "0 8 * * 1-5", "default_config": {"action": "due_date_track"}, "difficulty": "medium", "required_services": ["gmail"]},
]


def upgrade() -> None:
    op.create_table(
        "fiscal_transactions",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("organization_id", sa.Integer, sa.ForeignKey("organizations.id"), nullable=True),
        sa.Column("date", sa.String(10), nullable=False),
        sa.Column("montant", sa.Float, nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("categorie_id", sa.String(50), nullable=True),
        sa.Column("type", sa.String(20), nullable=True),
        sa.Column("deductible", sa.String(30), nullable=False, server_default=sa.text("'non'")),
        sa.Column("annee", sa.Integer, nullable=True),
        sa.Column("mois", sa.Integer, nullable=True),
        sa.Column("source", sa.String(30), nullable=False, server_default=sa.text("'manuel'")),
        sa.Column("source_ref", sa.String(200), nullable=True),
        sa.Column("note", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )

    op.create_table(
        "fiscal_factures",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("organization_id", sa.Integer, sa.ForeignKey("organizations.id"), nullable=True),
        sa.Column("date", sa.String(10), nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("montant", sa.Float, nullable=False),
        sa.Column("categorie", sa.String(50), nullable=False),
        sa.Column("deductible", sa.String(30), nullable=False),
        sa.Column("fichier_path", sa.Text, nullable=True),
        sa.Column("annee", sa.Integer, nullable=True),
        sa.Column("fournisseur", sa.String(200), nullable=True),
        sa.Column("note", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )

    op.create_table(
        "fiscal_config",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("organization_id", sa.Integer, sa.ForeignKey("organizations.id"), nullable=True),
        sa.Column("config", sa.Text, nullable=False, server_default=sa.text("'{}'")),
        sa.Column("categories", sa.Text, nullable=False, server_default=sa.text("'[]'")),
        sa.Column("annee_fiscale", sa.Integer, nullable=False, server_default=sa.text("2026")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    )

    # Seed default fiscal config for org 1
    conn = op.get_bind()
    conn.execute(
        sa.text(
            "INSERT INTO fiscal_config (organization_id, config, categories, annee_fiscale) "
            "VALUES (1, :config, :categories, 2026)"
        ),
        {
            "config": json.dumps({
                "proprietaire": {"nom": "Simon Pelletier", "adresse": "778, rue Beaulieu, Sept-Iles, QC G4R 1P7"},
                "locataire": {"nom": "Maxime Servant", "loyer_mensuel": 1000},
                "repartition_maison": {"location_pct": 30, "bureau_pct": 10, "personnel_pct": 60},
                "employeur": {"nom": "Iron Ore Company of Canada"},
            }),
            "categories": json.dumps(DEFAULT_CATEGORIES),
        },
    )

    # Seed fiscal automation templates
    for t in FISCAL_TEMPLATES:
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
    # Remove fiscal templates
    op.get_bind().execute(
        sa.text("DELETE FROM automation_templates WHERE name IN ('Mail Sorter', 'Fiscal Categorizer', 'CSV Bank Import', 'Fiscal Report Generator', 'Budget Monitor', 'Invoice Due Date Tracker')")
    )
    op.drop_table("fiscal_config")
    op.drop_table("fiscal_factures")
    op.drop_table("fiscal_transactions")
