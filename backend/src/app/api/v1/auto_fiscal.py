"""Automation Hub - Fiscal tracker API endpoints."""

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status

from app.api.deps import get_tenant_conn, require_permission
from app.core.response import api_response
from app.models.fiscal import chart_of_accounts
from app.schemas.fiscal import FactureCreate, TransactionCreate, TransactionUpdate
from app.services import fiscal_invoice_service, fiscal_service

router = APIRouter(prefix="/auto/fiscal", tags=["auto-fiscal"])


# ---------------------------------------------------------------------------
# Transactions
# ---------------------------------------------------------------------------


@router.get("/transactions", response_model=dict[str, Any])
async def list_transactions(
    annee: int | None = None,
    mois: int | None = None,
    categorie: str | None = None,
    deductible: str | None = None,
    company_id: str | None = None,
    skip: int = 0,
    limit: int = 100,
    conn=Depends(get_tenant_conn),
) -> dict[str, Any]:
    """List fiscal transactions with optional filters."""
    transactions = await fiscal_service.get_transactions(
        conn,
        annee=annee,
        mois=mois,
        categorie=categorie,
        deductible=deductible,
        skip=skip,
        limit=limit,
    )
    if company_id:
        transactions = [
            t for t in transactions if t.get("company_id") == company_id
        ]
    return api_response(transactions)


@router.post(
    "/transactions",
    response_model=dict[str, Any],
    status_code=status.HTTP_201_CREATED,
)
async def create_transaction(
    data: TransactionCreate,
    conn=Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("fiscal:write")),
) -> dict[str, Any]:
    """Create a new fiscal transaction."""
    transaction = await fiscal_service.create_transaction(conn, data.model_dump())
    return api_response(transaction)


@router.patch("/transactions/{tx_id}", response_model=dict[str, Any])
async def update_transaction(
    tx_id: int,
    data: TransactionUpdate,
    conn=Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("fiscal:write")),
) -> dict[str, Any]:
    """Update a fiscal transaction."""
    updated = await fiscal_service.update_transaction(
        conn, tx_id, data.model_dump(exclude_unset=True)
    )
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transaction not found",
        )
    return api_response(updated)


@router.delete("/transactions/{tx_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_transaction(
    tx_id: int,
    conn=Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("fiscal:write")),
) -> None:
    """Delete a fiscal transaction."""
    deleted = await fiscal_service.delete_transaction(conn, tx_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transaction not found",
        )


# ---------------------------------------------------------------------------
# Factures
# ---------------------------------------------------------------------------


@router.get("/factures", response_model=dict[str, Any])
async def list_factures(
    annee: int | None = None,
    categorie: str | None = None,
    company_id: str | None = None,
    skip: int = 0,
    limit: int = 100,
    conn=Depends(get_tenant_conn),
) -> dict[str, Any]:
    """List invoices with optional filters."""
    factures = await fiscal_service.get_factures(
        conn, annee=annee, categorie=categorie, skip=skip, limit=limit
    )
    if company_id:
        factures = [f for f in factures if f.get("company_id") == company_id]
    return api_response(factures)


@router.post(
    "/factures",
    response_model=dict[str, Any],
    status_code=status.HTTP_201_CREATED,
)
async def create_facture(
    data: FactureCreate,
    conn=Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("fiscal:write")),
) -> dict[str, Any]:
    """Create a new invoice."""
    facture = await fiscal_service.create_facture(conn, data.model_dump())
    return api_response(facture)


@router.delete("/factures/{facture_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_facture(
    facture_id: int,
    conn=Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("fiscal:write")),
) -> None:
    """Delete an invoice."""
    deleted = await fiscal_service.delete_facture(conn, facture_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Facture not found",
        )


# ---------------------------------------------------------------------------
# Rapport fiscal & Budget
# ---------------------------------------------------------------------------


@router.get("/rapport/{annee}", response_model=dict[str, Any])
async def get_rapport_fiscal(
    annee: int,
    conn=Depends(get_tenant_conn),
) -> dict[str, Any]:
    """Generate T776/T2125 fiscal report for a given year."""
    rapport = await fiscal_service.get_rapport_fiscal(conn, annee)
    return api_response(rapport)


@router.get("/budget", response_model=dict[str, Any])
async def get_budget(
    annee: int = Query(default_factory=lambda: datetime.now().year),
    conn=Depends(get_tenant_conn),
) -> dict[str, Any]:
    """Generate monthly/annual budget summary."""
    budget = await fiscal_service.get_budget(conn, annee)
    return api_response(budget)


# ---------------------------------------------------------------------------
# CSV Import
# ---------------------------------------------------------------------------


@router.post("/import-csv", response_model=dict[str, Any])
async def import_csv(
    file: UploadFile = File(...),
    bank_type: str | None = None,
    conn=Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("fiscal:write")),
) -> dict[str, Any]:
    """Import a bank CSV statement (BMO, Desjardins, RBC, TD)."""
    csv_bytes = await file.read()
    result = await fiscal_service.import_csv(conn, csv_bytes, bank_type=bank_type)
    return api_response(result)


# ---------------------------------------------------------------------------
# Config & Categories
# ---------------------------------------------------------------------------


@router.get("/config", response_model=dict[str, Any])
async def get_config(
    conn=Depends(get_tenant_conn),
) -> dict[str, Any]:
    """Get fiscal configuration."""
    config = await fiscal_service.get_fiscal_config(conn)
    return api_response(config or {})


@router.put("/config", response_model=dict[str, Any])
async def update_config(
    data: dict[str, Any],
    conn=Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("fiscal:write")),
) -> dict[str, Any]:
    """Update fiscal configuration."""
    org_id = getattr(conn, "org_id", None)
    config = await fiscal_service.save_fiscal_config(conn, org_id, data)
    return api_response(config or {})


@router.get("/categories", response_model=dict[str, Any])
async def get_categories(
    conn=Depends(get_tenant_conn),
) -> dict[str, Any]:
    """Get categorization rules."""
    config = await fiscal_service.get_fiscal_config(conn)
    categories = (
        config.get("categories", fiscal_service.DEFAULT_CATEGORIES)
        if config
        else fiscal_service.DEFAULT_CATEGORIES
    )
    return api_response(categories)


@router.put("/categories", response_model=dict[str, Any])
async def update_categories(
    data: list[dict[str, Any]],
    conn=Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("fiscal:write")),
) -> dict[str, Any]:
    """Update categorization rules."""
    org_id = getattr(conn, "org_id", None)
    # Get existing config or create empty
    existing = await fiscal_service.get_fiscal_config(conn)
    config_data = existing.get("config", {}) if existing else {}
    result = await fiscal_service.save_fiscal_config(
        conn, org_id, config_data, categories_data=data
    )
    return api_response(result or {})


# ---------------------------------------------------------------------------
# Companies / Profiles
# ---------------------------------------------------------------------------


@router.get("/companies", response_model=dict[str, Any])
async def list_companies(
    conn=Depends(get_tenant_conn),
) -> dict[str, Any]:
    """List all fiscal company profiles."""
    companies = await fiscal_invoice_service.get_companies(conn, conn.org_id)
    return api_response(companies)


@router.get("/companies/{company_id}", response_model=dict[str, Any])
async def get_company(
    company_id: str,
    conn=Depends(get_tenant_conn),
) -> dict[str, Any]:
    """Get a single fiscal company profile."""
    company = await fiscal_invoice_service.get_company(conn, company_id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")
    return api_response(company)


@router.patch("/companies/{company_id}", response_model=dict[str, Any])
async def update_company(
    company_id: str,
    data: dict[str, Any],
    conn=Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("fiscal:write")),
) -> dict[str, Any]:
    """Update a fiscal company profile."""
    updated = await fiscal_invoice_service.update_company(conn, company_id, data)
    return api_response(updated)


# ---------------------------------------------------------------------------
# Invoice Upload
# ---------------------------------------------------------------------------


@router.post("/factures/upload", response_model=dict[str, Any])
async def upload_facture(
    company_id: str = Form("personnel"),
    file: UploadFile = File(...),
    conn=Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("fiscal:write")),
) -> dict[str, Any]:
    """Upload and process a PDF/image invoice via Claude Vision."""
    file_bytes = await file.read()
    result = await fiscal_invoice_service.process_document(
        conn,
        file_bytes,
        file.content_type or "application/pdf",
        file.filename or "document",
        company_id,
        conn.org_id,
    )
    return api_response(result)


# ---------------------------------------------------------------------------
# Transaction Classification (AI)
# ---------------------------------------------------------------------------


@router.post("/transactions/{tx_id}/classify", response_model=dict[str, Any])
async def classify_transaction(
    tx_id: int,
    conn=Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("fiscal:write")),
) -> dict[str, Any]:
    """Reclassify a single transaction via the Fiscal Categorizer AI skill."""
    result = await fiscal_invoice_service.classify_transaction_ai(
        conn, tx_id, conn.org_id
    )
    return api_response(result)


@router.post("/transactions/classify-all", response_model=dict[str, Any])
async def classify_all_transactions(
    company_id: str | None = None,
    annee: int | None = None,
    conn=Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("fiscal:write")),
) -> dict[str, Any]:
    """Batch classify all uncategorized transactions."""
    result = await fiscal_invoice_service.classify_all_pending(
        conn, company_id, annee, conn.org_id
    )
    return api_response(result)


# ---------------------------------------------------------------------------
# CTI / RTI
# ---------------------------------------------------------------------------


@router.get("/cti-rti", response_model=dict[str, Any])
async def get_cti_rti(
    company_id: str = "aiflow",
    annee: int = 2026,
    conn=Depends(get_tenant_conn),
) -> dict[str, Any]:
    """Compute CTI/RTI totals from factures for a company/year."""
    result = await fiscal_invoice_service.get_cti_rti_summary(
        conn, company_id, annee, conn.org_id
    )
    return api_response(result)


# ---------------------------------------------------------------------------
# Chart of Accounts
# ---------------------------------------------------------------------------


@router.get("/accounts", response_model=dict[str, Any])
async def list_accounts(
    company_id: str | None = None,
    conn=Depends(get_tenant_conn),
) -> dict[str, Any]:
    """List chart of accounts entries."""
    from sqlalchemy import select

    query = select(chart_of_accounts).where(
        chart_of_accounts.c.organization_id == conn.org_id
    )
    if company_id:
        query = query.where(chart_of_accounts.c.company_id == company_id)
    result = await conn.execute(query.order_by(chart_of_accounts.c.code))
    return api_response([dict(r._mapping) for r in result.fetchall()])


@router.post(
    "/accounts",
    response_model=dict[str, Any],
    status_code=status.HTTP_201_CREATED,
)
async def create_account(
    data: dict[str, Any],
    conn=Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("fiscal:write")),
) -> dict[str, Any]:
    """Create a chart of accounts entry."""
    from sqlalchemy import insert

    data["organization_id"] = conn.org_id
    result = await conn.execute(
        insert(chart_of_accounts).values(**data).returning(chart_of_accounts)
    )
    await conn.commit()
    row = result.fetchone()
    return api_response(dict(row._mapping))
