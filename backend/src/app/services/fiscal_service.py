"""Service fiscal: transactions, factures, rapports T776/T2125, import CSV."""

import csv
import io
import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import delete, desc, insert, select, update

from app.models.fiscal import fiscal_config, fiscal_factures, fiscal_transactions

# Default categorization rules
DEFAULT_CATEGORIES: list[dict[str, Any]] = [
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

# Bank CSV format detection
BANK_FORMATS: dict[str, dict[str, Any]] = {
    "bmo": {"header_pattern": "Transaction Date,Description,Amount", "date_col": 0, "desc_col": 1, "amount_col": 2, "date_format": "%Y%m%d"},
    "desjardins": {"header_pattern": "Maxi-Carte,Type de transaction", "date_col": 2, "desc_col": 4, "amount_col": 3, "date_format": "%Y%m%d"},
    "rbc": {"header_pattern": "Account Type,Account Number,Transaction Date", "date_col": 2, "desc_col": 4, "amount_col": 6, "date_format": "%m/%d/%Y"},
    "td": {"header_pattern": "Date,Description,Withdrawals,Deposits", "date_col": 0, "desc_col": 1, "amount_col": 2, "date_format": "%m/%d/%Y"},
}


# ---------------------------------------------------------------------------
# Transactions
# ---------------------------------------------------------------------------

async def get_transactions(
    conn: Any,
    org_id: int | None = None,
    annee: int | None = None,
    mois: int | None = None,
    categorie: str | None = None,
    deductible: str | None = None,
    skip: int = 0,
    limit: int = 100,
) -> list[dict[str, Any]]:
    """List transactions with optional filters."""
    query = select(fiscal_transactions).order_by(desc(fiscal_transactions.c.date))
    if org_id:
        query = query.where(fiscal_transactions.c.organization_id == org_id)
    if annee:
        query = query.where(fiscal_transactions.c.annee == annee)
    if mois:
        query = query.where(fiscal_transactions.c.mois == mois)
    if categorie:
        query = query.where(fiscal_transactions.c.categorie_id == categorie)
    if deductible:
        query = query.where(fiscal_transactions.c.deductible == deductible)
    result = await conn.execute(query.offset(skip).limit(limit))
    return [dict(row._mapping) for row in result.fetchall()]


async def create_transaction(
    conn: Any, data: dict[str, Any]
) -> dict[str, Any]:
    """Create a transaction. Auto-fills annee/mois from date."""
    if data.get("date") and not data.get("annee"):
        parts = data["date"].split("-")
        data["annee"] = int(parts[0])
        data["mois"] = int(parts[1])
    result = await conn.execute(
        insert(fiscal_transactions).values(**data).returning(fiscal_transactions)
    )
    await conn.commit()
    row = result.fetchone()
    return dict(row._mapping) if row else {}


async def update_transaction(
    conn: Any, tx_id: int, data: dict[str, Any]
) -> dict[str, Any] | None:
    """Update a transaction by ID."""
    result = await conn.execute(
        update(fiscal_transactions)
        .where(fiscal_transactions.c.id == tx_id)
        .values(**data)
        .returning(fiscal_transactions)
    )
    await conn.commit()
    row = result.fetchone()
    return dict(row._mapping) if row else None


async def delete_transaction(conn: Any, tx_id: int) -> bool:
    """Delete a transaction by ID."""
    result = await conn.execute(
        delete(fiscal_transactions).where(fiscal_transactions.c.id == tx_id)
    )
    await conn.commit()
    return result.rowcount > 0


# ---------------------------------------------------------------------------
# Factures
# ---------------------------------------------------------------------------

async def get_factures(
    conn: Any,
    org_id: int | None = None,
    annee: int | None = None,
    categorie: str | None = None,
    skip: int = 0,
    limit: int = 100,
) -> list[dict[str, Any]]:
    """List invoices with optional filters."""
    query = select(fiscal_factures).order_by(desc(fiscal_factures.c.date))
    if org_id:
        query = query.where(fiscal_factures.c.organization_id == org_id)
    if annee:
        query = query.where(fiscal_factures.c.annee == annee)
    if categorie:
        query = query.where(fiscal_factures.c.categorie == categorie)
    result = await conn.execute(query.offset(skip).limit(limit))
    return [dict(row._mapping) for row in result.fetchall()]


async def create_facture(
    conn: Any, data: dict[str, Any]
) -> dict[str, Any]:
    """Create an invoice. Auto-fills annee from date."""
    if data.get("date") and not data.get("annee"):
        data["annee"] = int(data["date"].split("-")[0])
    result = await conn.execute(
        insert(fiscal_factures).values(**data).returning(fiscal_factures)
    )
    await conn.commit()
    row = result.fetchone()
    return dict(row._mapping) if row else {}


async def delete_facture(conn: Any, facture_id: int) -> bool:
    """Delete an invoice by ID."""
    result = await conn.execute(
        delete(fiscal_factures).where(fiscal_factures.c.id == facture_id)
    )
    await conn.commit()
    return result.rowcount > 0


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

async def get_fiscal_config(
    conn: Any, org_id: int | None = None
) -> dict[str, Any] | None:
    """Get fiscal configuration (with JSON parsing)."""
    query = select(fiscal_config)
    if org_id:
        query = query.where(fiscal_config.c.organization_id == org_id)
    result = await conn.execute(query.limit(1))
    row = result.fetchone()
    if not row:
        return None
    d = dict(row._mapping)
    for field in ("config", "categories"):
        if d.get(field) and isinstance(d[field], str):
            try:
                d[field] = json.loads(d[field])
            except (json.JSONDecodeError, TypeError):
                pass
    return d


async def save_fiscal_config(
    conn: Any,
    org_id: int | None,
    config_data: dict[str, Any] | str,
    categories_data: list[dict[str, Any]] | str | None = None,
) -> dict[str, Any] | None:
    """Create or update fiscal config."""
    existing = await get_fiscal_config(conn, org_id)
    values: dict[str, Any] = {
        "organization_id": org_id,
        "config": json.dumps(config_data) if isinstance(config_data, dict) else config_data,
        "updated_at": datetime.now(timezone.utc),
    }
    if categories_data is not None:
        values["categories"] = (
            json.dumps(categories_data) if isinstance(categories_data, list) else categories_data
        )
    if existing:
        await conn.execute(
            update(fiscal_config)
            .where(fiscal_config.c.id == existing["id"])
            .values(**values)
        )
    else:
        values["categories"] = values.get("categories", json.dumps(DEFAULT_CATEGORIES))
        await conn.execute(insert(fiscal_config).values(**values))
    await conn.commit()
    return await get_fiscal_config(conn, org_id)


# ---------------------------------------------------------------------------
# Categorization
# ---------------------------------------------------------------------------

def categorize_transaction(
    description: str, categories: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    """Match description against category patterns.

    Returns dict with categorie_id, type, deductible.
    """
    cats = categories or DEFAULT_CATEGORIES
    desc_upper = description.upper()
    for cat in cats:
        for pattern in cat.get("patterns", []):
            if pattern.upper() in desc_upper:
                return {
                    "categorie_id": cat["id"],
                    "type": cat.get("type", "variable"),
                    "deductible": cat.get("deductible", "non"),
                }
    return {"categorie_id": None, "type": "variable", "deductible": "non"}


# ---------------------------------------------------------------------------
# CSV Import (multi-bank)
# ---------------------------------------------------------------------------

def detect_bank_format(csv_text: str) -> str | None:
    """Auto-detect bank format from CSV header."""
    first_lines = csv_text[:500].upper()
    for bank, fmt in BANK_FORMATS.items():
        if fmt["header_pattern"].upper() in first_lines:
            return bank
    # Heuristic: Desjardins has "Maxi-Carte" in first data lines
    if "MAXI-CARTE" in first_lines:
        return "desjardins"
    return None


def parse_csv_transactions(
    csv_text: str, bank_type: str | None = None
) -> list[dict[str, Any]]:
    """Parse bank CSV into transaction dicts."""
    if not bank_type:
        bank_type = detect_bank_format(csv_text)
    if not bank_type:
        raise ValueError(
            "Format CSV non reconnu. Banques supportees: BMO, Desjardins, RBC, TD"
        )

    fmt = BANK_FORMATS[bank_type]
    transactions: list[dict[str, Any]] = []

    reader = csv.reader(io.StringIO(csv_text))
    header_found = False

    for row in reader:
        if not row or len(row) < 3:
            continue
        # Skip header lines
        if not header_found:
            joined = ",".join(row).upper()
            if any(h in joined for h in ["DATE", "TRANSACTION", "MAXI-CARTE", "ACCOUNT"]):
                header_found = True
                continue
            # Desjardins has metadata before header
            if "données" in ",".join(row).lower():
                continue
            date_cell = row[fmt["date_col"]] if len(row) > fmt["date_col"] else ""
            if not any(c.isdigit() for c in date_cell):
                continue
            header_found = True

        try:
            date_str = row[fmt["date_col"]].strip().strip("'")
            desc_val = row[fmt["desc_col"]].strip().strip("'")
            amount_str = (
                row[fmt["amount_col"]]
                .strip()
                .replace(",", ".")
                .replace("$", "")
                .replace(" ", "")
            )

            if not date_str or not amount_str:
                continue

            # Parse date
            try:
                dt = datetime.strptime(date_str, fmt["date_format"])
                date_formatted = dt.strftime("%Y-%m-%d")
            except ValueError:
                continue

            montant = float(amount_str)

            transactions.append({
                "date": date_formatted,
                "montant": montant,
                "description": desc_val,
                "annee": dt.year,
                "mois": dt.month,
                "source": "releve",
            })
        except (IndexError, ValueError):
            continue

    return transactions


async def import_csv(
    conn: Any,
    csv_bytes: bytes,
    bank_type: str | None = None,
    categories: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Import bank CSV: parse, categorize, insert transactions."""
    csv_text = csv_bytes.decode("utf-8", errors="replace")

    if not bank_type:
        bank_type = detect_bank_format(csv_text)

    raw_transactions = parse_csv_transactions(csv_text, bank_type)

    imported = 0
    categorized = 0
    uncategorized = 0

    for tx in raw_transactions:
        cat = categorize_transaction(tx["description"], categories)
        tx.update(cat)
        if cat["categorie_id"]:
            categorized += 1
        else:
            uncategorized += 1
        await conn.execute(insert(fiscal_transactions).values(**tx))
        imported += 1

    await conn.commit()

    return {
        "bank_type": bank_type,
        "total_parsed": len(raw_transactions),
        "imported": imported,
        "categorized": categorized,
        "uncategorized": uncategorized,
    }


# ---------------------------------------------------------------------------
# Fiscal Report (T776 / T2125)
# ---------------------------------------------------------------------------

async def get_rapport_fiscal(
    conn: Any, annee: int, org_id: int | None = None
) -> dict[str, Any]:
    """Generate complete fiscal report for a year (T776/T2125 calculations)."""
    # Get config
    config = await get_fiscal_config(conn, org_id)
    repartition = (
        config.get("config", {}).get("repartition_maison", {}) if config else {}
    )
    location_pct = repartition.get("location_pct", 30) / 100
    bureau_pct = repartition.get("bureau_pct", 10) / 100

    # Get all transactions for the year
    txs = await get_transactions(conn, org_id=org_id, annee=annee, limit=10000)

    # Group by category
    by_category: dict[str, dict[str, Any]] = {}
    for tx in txs:
        cat = tx.get("categorie_id") or "non_categorise"
        if cat not in by_category:
            by_category[cat] = {"total": 0, "transactions": []}
        by_category[cat]["total"] += tx["montant"]
        by_category[cat]["transactions"].append(tx)

    # Calculate revenues
    revenus = {
        "emploi": abs(by_category.get("paie", {}).get("total", 0)),
        "loyer_brut": abs(by_category.get("loyer_recu", {}).get("total", 0)),
    }

    # House expenses (for deductions)
    depenses_maison: dict[str, float] = {}
    for cat_id in ["hypotheque", "hydro", "telus", "assurance_intact"]:
        if cat_id in by_category:
            depenses_maison[cat_id] = abs(by_category[cat_id]["total"])

    total_maison = sum(depenses_maison.values())

    # T776 - Location deductions
    deductions_location = {k: round(v * location_pct, 2) for k, v in depenses_maison.items()}
    total_location = round(total_maison * location_pct, 2)

    # T2125 - Bureau deductions
    deductions_bureau = {k: round(v * bureau_pct, 2) for k, v in depenses_maison.items()}
    total_bureau = round(total_maison * bureau_pct, 2)

    # Software deductions (100%)
    logiciels = abs(by_category.get("logiciel", {}).get("total", 0))

    # RRSP
    reer = abs(by_category.get("reer", {}).get("total", 0))

    # Medical
    medical = abs(
        sum(by_category.get(c, {}).get("total", 0) for c in ["pharmacie", "sante"])
    )

    # Variable expenses
    depenses_variables: dict[str, float] = {}
    for cat_id in ["epicerie", "restaurant", "essence", "pharmacie", "sante"]:
        if cat_id in by_category:
            depenses_variables[cat_id] = abs(by_category[cat_id]["total"])

    return {
        "annee": annee,
        "revenus": revenus,
        "depenses_maison": depenses_maison,
        "total_depenses_maison": total_maison,
        "repartition": {
            "location_pct": location_pct * 100,
            "bureau_pct": bureau_pct * 100,
        },
        "deductions_t776_location": deductions_location,
        "total_deduction_location": total_location,
        "deductions_t2125_bureau": deductions_bureau,
        "total_deduction_bureau": total_bureau,
        "logiciels_deductibles": logiciels,
        "reer": reer,
        "frais_medicaux": medical,
        "depenses_variables": depenses_variables,
        "revenu_net_estime": (
            revenus["emploi"]
            + revenus["loyer_brut"]
            - total_location
            - total_bureau
            - logiciels
            - reer
        ),
        "nb_transactions": len(txs),
        "nb_categories": len(by_category),
    }


# ---------------------------------------------------------------------------
# Budget
# ---------------------------------------------------------------------------

async def get_budget(
    conn: Any, annee: int, org_id: int | None = None
) -> dict[str, Any]:
    """Generate monthly/annual budget summary."""
    txs = await get_transactions(conn, org_id=org_id, annee=annee, limit=10000)

    # Group by month and category
    by_month: dict[tuple[int, str], float] = {}
    for tx in txs:
        mois = tx.get("mois", 0)
        cat = tx.get("categorie_id") or "non_categorise"
        key = (mois, cat)
        by_month[key] = by_month.get(key, 0) + tx["montant"]

    # Calculate monthly averages
    months_with_data = len({tx.get("mois") for tx in txs if tx.get("mois")})
    if months_with_data == 0:
        months_with_data = 1

    categories_summary: dict[str, dict[str, Any]] = {}
    for (mois, cat), total in by_month.items():
        if cat not in categories_summary:
            categories_summary[cat] = {"total": 0, "months": {}}
        categories_summary[cat]["total"] += total
        categories_summary[cat]["months"][mois] = total

    for cat_data in categories_summary.values():
        cat_data["moyenne_mensuelle"] = round(cat_data["total"] / months_with_data, 2)

    return {
        "annee": annee,
        "mois_avec_donnees": months_with_data,
        "categories": categories_summary,
        "total_revenus": sum(
            v["total"] for v in categories_summary.values() if v["total"] > 0
        ),
        "total_depenses": abs(
            sum(v["total"] for v in categories_summary.values() if v["total"] < 0)
        ),
    }
