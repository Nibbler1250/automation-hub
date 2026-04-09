"""Enhance fiscal schema: add columns to factures/transactions, add fiscal_companies and chart_of_accounts.

Revision ID: 012
Revises: 011
Create Date: 2026-03-16
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "012"
down_revision: Union[str, None] = "011"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _column_exists(table_name: str, column_name: str) -> bool:
    conn = op.get_bind()
    result = conn.execute(sa.text(f"PRAGMA table_info({table_name})"))
    return any(row[1] == column_name for row in result)


def _table_exists(table_name: str) -> bool:
    conn = op.get_bind()
    result = conn.execute(
        sa.text(
            "SELECT count(*) FROM sqlite_master "
            "WHERE type='table' AND name=:name"
        ),
        {"name": table_name},
    )
    return result.scalar() > 0


def upgrade() -> None:
    # --- New columns on fiscal_factures ---
    for col_name, col_type in [
        ("company_id", sa.String(50)),
        ("montant_ht", sa.Float),
        ("montant_tps", sa.Float),
        ("montant_tvq", sa.Float),
        ("tps_number", sa.String(20)),
        ("tvq_number", sa.String(20)),
        ("fiscal_category", sa.String(50)),
        ("deductible_pct", sa.Float),
        ("cti_amount", sa.Float),
        ("rti_amount", sa.Float),
        ("confidence", sa.Float),
        ("raw_text", sa.Text),
        ("parent_facture_id", sa.Integer),
    ]:
        if not _column_exists("fiscal_factures", col_name):
            op.add_column("fiscal_factures", sa.Column(col_name, col_type, nullable=True))

    if not _column_exists("fiscal_factures", "status"):
        op.add_column(
            "fiscal_factures",
            sa.Column("status", sa.String(20), server_default=sa.text("'draft'"), nullable=True),
        )

    # --- New columns on fiscal_transactions ---
    for col_name, col_type in [
        ("company_id", sa.String(50)),
        ("tps_inclus", sa.Float),
        ("tvq_inclus", sa.Float),
        ("cti_reclamable", sa.Boolean),
        ("confidence", sa.Float),
        ("compte_debit", sa.String(10)),
        ("compte_credit", sa.String(10)),
        ("parent_tx_id", sa.Integer),
    ]:
        if not _column_exists("fiscal_transactions", col_name):
            op.add_column("fiscal_transactions", sa.Column(col_name, col_type, nullable=True))

    # --- New table: fiscal_companies ---
    if _table_exists("fiscal_companies"):
        return
    op.create_table(
        "fiscal_companies",
        sa.Column("id", sa.String(50), primary_key=True),
        sa.Column("organization_id", sa.Integer, sa.ForeignKey("organizations.id"), nullable=True),
        sa.Column("nom", sa.String(200), nullable=False),
        sa.Column("type", sa.String(20), nullable=False),
        sa.Column("numero_entreprise", sa.String(50), nullable=True),
        sa.Column("tps_number", sa.String(20), nullable=True),
        sa.Column("tvq_number", sa.String(20), nullable=True),
        sa.Column("tps_inscrit", sa.Boolean, server_default=sa.text("'0'")),
        sa.Column("bureau_domicile_pct", sa.Float, server_default=sa.text("'30.0'")),
        sa.Column("annee_debut", sa.Integer, nullable=True),
        sa.Column("config", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
    )

    # --- New table: chart_of_accounts ---
    if _table_exists("chart_of_accounts"):
        return
    op.create_table(
        "chart_of_accounts",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("organization_id", sa.Integer, sa.ForeignKey("organizations.id"), nullable=True),
        sa.Column("company_id", sa.String(50), nullable=True),
        sa.Column("code", sa.String(20), nullable=False),
        sa.Column("nom", sa.String(200), nullable=False),
        sa.Column("type", sa.String(30), nullable=False),
        sa.Column("categorie_parent", sa.String(50), nullable=True),
        sa.Column("t776_line", sa.String(20), nullable=True),
        sa.Column("t2125_line", sa.String(20), nullable=True),
        sa.Column("deductible_default", sa.String(30), server_default=sa.text("'non'")),
        sa.Column("is_active", sa.Boolean, server_default=sa.text("'1'")),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
    )

    # --- Seed fiscal_companies ---
    op.execute(sa.text("""
        INSERT INTO fiscal_companies (id, organization_id, nom, type, bureau_domicile_pct, annee_debut)
        VALUES ('personnel', 1, 'Simon Pelletier', 'personnel', 30.0, 2020)
    """))
    op.execute(sa.text("""
        INSERT INTO fiscal_companies (id, organization_id, nom, type, tps_inscrit, bureau_domicile_pct, annee_debut)
        VALUES ('aiflow', 1, 'AI Flow Systems Inc.', 'entreprise', 0, 30.0, 2026)
    """))

    # --- Seed chart_of_accounts ---
    accounts = [
        ("5200", "aiflow", "Publicité", "depense", "T2125", "8521", "non"),
        ("5210", "aiflow", "Repas et frais de représentation", "depense", "T2125", "8523", "non"),
        ("5220", "aiflow", "Créances irrécouvrables", "depense", "T2125", "8590", "non"),
        ("5230", "aiflow", "Assurances", "depense", "T2125", "8690", "non"),
        ("5240", "aiflow", "Intérêts et frais bancaires", "depense", "T2125", "8710", "non"),
        ("5250", "aiflow", "Bureau à domicile", "depense", "T2125", "9945", "non"),
        ("5260", "aiflow", "Fournitures de bureau", "depense", "T2125", "8811", "non"),
        ("5270", "aiflow", "Honoraires professionnels", "depense", "T2125", "8860", "non"),
        ("5280", "aiflow", "Salaires et avantages", "depense", "T2125", "9060", "non"),
        ("5290", "aiflow", "Frais de déplacement", "depense", "T2125", "9200", "non"),
        ("5300", "aiflow", "Téléphone et internet", "depense", "T2125", "9220", "non"),
        ("5310", "aiflow", "Logiciels et technologies", "depense", "T2125", "8871", "non"),
        ("5320", "aiflow", "Formation", "depense", "T2125", "8871", "non"),
        ("5330", "aiflow", "Autres dépenses", "depense", "T2125", "9270", "non"),
        ("4100", "aiflow", "Revenus consulting", "revenu", "T2125", "8000", "non"),
        ("4200", "aiflow", "Revenus SaaS", "revenu", "T2125", "8000", "non"),
        ("8810", "personnel", "Publicité location", "depense", "T776", "8810", "location_bureau"),
        ("8860", "personnel", "Assurances location", "depense", "T776", "8860", "location_bureau"),
        ("8871", "personnel", "Intérêts hypothécaires", "depense", "T776", "8871", "location_bureau"),
        ("8960", "personnel", "Entretien et réparations", "depense", "T776", "8960", "location_bureau"),
        ("9180", "personnel", "Impôts fonciers", "depense", "T776", "9180", "location_bureau"),
        ("9200", "personnel", "Services publics", "depense", "T776", "9200", "location_bureau"),
        ("9949", "personnel", "Autres dépenses location", "depense", "T776", "9949", "location_bureau"),
        ("4000", "personnel", "Revenus de location bruts", "revenu", "T776", "8141", "non"),
    ]
    for code, cid, nom, typ, form, line, ded in accounts:
        t776 = f"'{line}'" if form == "T776" else "NULL"
        t2125 = f"'{line}'" if form == "T2125" else "NULL"
        op.execute(sa.text(f"""
            INSERT INTO chart_of_accounts (organization_id, company_id, code, nom, type, t776_line, t2125_line, deductible_default)
            VALUES (1, '{cid}', '{code}', '{nom}', '{typ}', {t776}, {t2125}, '{ded}')
        """))


def downgrade() -> None:
    op.drop_table("chart_of_accounts")
    op.drop_table("fiscal_companies")

    # Remove columns from fiscal_transactions
    with op.batch_alter_table("fiscal_transactions") as batch_op:
        for col in ["company_id", "tps_inclus", "tvq_inclus", "cti_reclamable",
                     "confidence", "compte_debit", "compte_credit", "parent_tx_id"]:
            batch_op.drop_column(col)

    # Remove columns from fiscal_factures
    with op.batch_alter_table("fiscal_factures") as batch_op:
        for col in ["company_id", "montant_ht", "montant_tps", "montant_tvq",
                     "tps_number", "tvq_number", "fiscal_category", "deductible_pct",
                     "cti_amount", "rti_amount", "confidence", "status", "raw_text",
                     "parent_facture_id"]:
            batch_op.drop_column(col)
