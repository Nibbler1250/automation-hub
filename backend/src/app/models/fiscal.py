"""Fiscal tracker models: transactions, factures, config, companies, chart of accounts."""

from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Table, Text, text
from sqlalchemy.sql import func

from app.db.database import metadata

fiscal_transactions = Table(
    "fiscal_transactions",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("organization_id", Integer, ForeignKey("organizations.id"), nullable=True),
    Column("date", String(10), nullable=False),  # YYYY-MM-DD
    Column("montant", Float, nullable=False),  # negatif=debit, positif=credit
    Column("description", Text, nullable=False),
    Column("categorie_id", String(50), nullable=True),  # hydro, telus, epicerie...
    Column("type", String(20), nullable=True),  # fixe, variable, epargne, revenu
    Column("deductible", String(30), nullable=False, server_default=text("'non'")),
    Column("annee", Integer, nullable=True),
    Column("mois", Integer, nullable=True),
    Column("source", String(30), nullable=False, server_default=text("'manuel'")),
    Column("source_ref", String(200), nullable=True),  # gmail_id, csv_line, etc.
    Column("note", Text, nullable=True),
    Column("company_id", String(50), nullable=True),
    Column("tps_inclus", Float, nullable=True),
    Column("tvq_inclus", Float, nullable=True),
    Column("cti_reclamable", Boolean, nullable=True),
    Column("confidence", Float, nullable=True),
    Column("compte_debit", String(10), nullable=True),
    Column("compte_credit", String(10), nullable=True),
    Column("parent_tx_id", Integer, nullable=True),
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    ),
)

fiscal_factures = Table(
    "fiscal_factures",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("organization_id", Integer, ForeignKey("organizations.id"), nullable=True),
    Column("date", String(10), nullable=False),
    Column("description", Text, nullable=False),
    Column("montant", Float, nullable=False),
    Column("categorie", String(50), nullable=False),
    Column("deductible", String(30), nullable=False),
    Column("fichier_path", Text, nullable=True),
    Column("annee", Integer, nullable=True),
    Column("fournisseur", String(200), nullable=True),
    Column("note", Text, nullable=True),
    Column("company_id", String(50), nullable=True),
    Column("montant_ht", Float, nullable=True),
    Column("montant_tps", Float, nullable=True),
    Column("montant_tvq", Float, nullable=True),
    Column("tps_number", String(20), nullable=True),
    Column("tvq_number", String(20), nullable=True),
    Column("fiscal_category", String(50), nullable=True),
    Column("deductible_pct", Float, nullable=True),
    Column("cti_amount", Float, nullable=True),
    Column("rti_amount", Float, nullable=True),
    Column("confidence", Float, nullable=True),
    Column("status", String(20), server_default=text("'draft'")),
    Column("raw_text", Text, nullable=True),
    Column("parent_facture_id", Integer, nullable=True),
    Column("email_id", String(100), nullable=True),
    Column("email_subject", String(500), nullable=True),
    Column("attachment_filename", String(200), nullable=True),
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    ),
)

fiscal_config = Table(
    "fiscal_config",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("organization_id", Integer, ForeignKey("organizations.id"), nullable=True),
    Column("config", Text, nullable=False, server_default=text("'{}'")),
    Column("categories", Text, nullable=False, server_default=text("'[]'")),
    Column("annee_fiscale", Integer, nullable=False, server_default=text("2026")),
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    ),
    Column("updated_at", DateTime(timezone=True), nullable=True),
)

fiscal_companies = Table(
    "fiscal_companies",
    metadata,
    Column("id", String(50), primary_key=True),
    Column("organization_id", Integer, ForeignKey("organizations.id"), nullable=True),
    Column("nom", String(200), nullable=False),
    Column("type", String(20), nullable=False),  # personnel | entreprise
    Column("numero_entreprise", String(50), nullable=True),
    Column("tps_number", String(20), nullable=True),
    Column("tvq_number", String(20), nullable=True),
    Column("tps_inscrit", Boolean, server_default=text("'0'")),
    Column("bureau_domicile_pct", Float, server_default=text("'30.0'")),
    Column("annee_debut", Integer, nullable=True),
    Column("config", Text, nullable=True),
    Column("created_at", DateTime, server_default=func.now()),
)

chart_of_accounts = Table(
    "chart_of_accounts",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("organization_id", Integer, ForeignKey("organizations.id"), nullable=True),
    Column("company_id", String(50), nullable=True),
    Column("code", String(20), nullable=False),
    Column("nom", String(200), nullable=False),
    Column("type", String(30), nullable=False),  # actif/passif/revenu/depense
    Column("categorie_parent", String(50), nullable=True),
    Column("t776_line", String(20), nullable=True),
    Column("t2125_line", String(20), nullable=True),
    Column("deductible_default", String(30), server_default=text("'non'")),
    Column("is_active", Boolean, server_default=text("'1'")),
    Column("created_at", DateTime, server_default=func.now()),
)
