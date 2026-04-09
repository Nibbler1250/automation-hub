"""Fiscal invoice processing service — extract, classify, split."""

import base64
import json
import logging
import os
import re
from typing import Any

from sqlalchemy import func, insert, select, update

from app.models.ai_skills import ai_skills
from app.models.fiscal import (
    chart_of_accounts,
    fiscal_companies,
    fiscal_factures,
    fiscal_transactions,
)
from app.services.claude_ai import ClaudeAIService

logger = logging.getLogger(__name__)


async def process_document(
    conn: Any,
    file_bytes: bytes,
    media_type: str,
    filename: str,
    company_id: str = "personnel",
    org_id: int = 1,
) -> dict[str, Any]:
    """Process a PDF/image invoice: extract via Claude Vision, classify, store."""
    # 1. Save file
    upload_dir = f"./data/fiscal/{company_id}"
    os.makedirs(upload_dir, exist_ok=True)
    file_path = os.path.join(upload_dir, filename)
    with open(file_path, "wb") as f:
        f.write(file_bytes)

    # 2. Extract via Claude Vision (Invoice Extractor skill id=7)
    ai = ClaudeAIService()
    b64 = base64.b64encode(file_bytes).decode()

    # Load Invoice Extractor skill prompts from DB
    result = await conn.execute(select(ai_skills).where(ai_skills.c.id == 7))
    skill_row = result.fetchone()
    if not skill_row:
        return {"error": "Invoice Extractor skill not found"}
    skill = dict(skill_row._mapping)

    client = ai.client

    # Choose content type based on media_type
    if media_type == "application/pdf":
        file_content_block = {
            "type": "document",
            "source": {
                "type": "base64",
                "media_type": "application/pdf",
                "data": b64,
            },
        }
    else:
        file_content_block = {
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": media_type,
                "data": b64,
            },
        }

    try:
        response = await client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=1024,
            temperature=0.0,
            system=skill.get("system_prompt", ""),
            messages=[
                {
                    "role": "user",
                    "content": [
                        file_content_block,
                        {
                            "type": "text",
                            "text": (
                                skill.get("user_prompt_template", "").replace(
                                    "{content}", f"[Document: {filename}]"
                                )
                            ),
                        },
                    ],
                }
            ],
        )
        raw_text = response.content[0].text
    except Exception as e:
        logger.error("Claude Vision error: %s", e)
        return {"error": str(e)}

    # Parse extracted JSON
    cleaned = re.sub(r"^```(?:json)?\s*", "", raw_text.strip())
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        extracted = json.loads(cleaned)
    except json.JSONDecodeError:
        extracted = {"raw_text": raw_text, "error": "Could not parse JSON"}

    # 3. Classify via Fiscal Categorizer (skill id=2)
    # Get the company type for context
    comp_result = await conn.execute(
        select(fiscal_companies).where(fiscal_companies.c.id == company_id)
    )
    comp_row = comp_result.fetchone()
    company = dict(comp_row._mapping) if comp_row else {"type": "personnel"}
    company_type = company.get("type", "personnel")

    classify_input = json.dumps(
        {
            "supplier_name": extracted.get("fournisseur")
            or extracted.get("supplier_name", ""),
            "invoice_label": extracted.get("description")
            or extracted.get("invoice_label", ""),
            "amount_ht": extracted.get("sous_total")
            or extracted.get("amount_ht", 0),
            "tps_amount": extracted.get("tps") or extracted.get("tps_amount", 0),
            "tvq_amount": extracted.get("tvq") or extracted.get("tvq_amount", 0),
            "company_type": company_type,
        }
    )

    classification = await ai.run_skill(
        {
            "id": 2,
            "system_prompt": skill.get("system_prompt", ""),
            "user_prompt_template": "Classifie: {content}",
            "model": "claude-haiku-4-5-20251001",
            "max_tokens": 512,
            "temperature": 0.0,
            "output_format": "json",
        },
        classify_input,
    )

    classified: dict[str, Any] = {}
    if classification.get("data") and isinstance(classification["data"], dict):
        classified = classification["data"]
    elif classification.get("data") and isinstance(classification["data"], str):
        try:
            cleaned2 = re.sub(
                r"^```(?:json)?\s*", "", classification["data"].strip()
            )
            cleaned2 = re.sub(r"\s*```$", "", cleaned2)
            classified = json.loads(cleaned2)
        except (json.JSONDecodeError, ValueError):
            pass

    # 4. Insert into fiscal_factures
    facture_data: dict[str, Any] = {
        "company_id": company_id,
        "date": extracted.get("date") or extracted.get("invoice_date"),
        "description": extracted.get("description")
        or extracted.get("invoice_label", filename),
        "montant": extracted.get("total") or extracted.get("amount_ttc", 0),
        "montant_ht": extracted.get("sous_total") or extracted.get("amount_ht"),
        "montant_tps": extracted.get("tps") or extracted.get("tps_amount"),
        "montant_tvq": extracted.get("tvq") or extracted.get("tvq_amount"),
        "fournisseur": extracted.get("fournisseur")
        or extracted.get("supplier_name"),
        "tps_number": extracted.get("numero_tps")
        or extracted.get("supplier_tps_number"),
        "tvq_number": extracted.get("numero_tvq")
        or extracted.get("supplier_tvq_number"),
        "categorie": classified.get("categorie_id")
        or classified.get("fiscal_category", ""),
        "deductible": classified.get("deductible", "non"),
        "deductible_pct": classified.get("deductible_pct", 0),
        "fiscal_category": classified.get("fiscal_category"),
        "cti_amount": classified.get("cti_amount"),
        "rti_amount": classified.get("rti_amount"),
        "confidence": classified.get("confidence")
        or extracted.get("confidence_level"),
        "organization_id": org_id,
        "status": "draft",
        "raw_text": raw_text,
        "fichier_path": file_path,
        "annee": (
            int(str(extracted.get("date", "2026"))[:4])
            if extracted.get("date")
            else 2026
        ),
    }

    # Remove None values
    facture_data = {k: v for k, v in facture_data.items() if v is not None}

    result = await conn.execute(
        insert(fiscal_factures).values(**facture_data).returning(fiscal_factures)
    )
    await conn.commit()
    row = result.fetchone()

    return dict(row._mapping) if row else facture_data


async def classify_transaction_ai(
    conn: Any,
    tx_id: int,
    org_id: int = 1,
) -> dict[str, Any]:
    """Reclassify a single transaction via the Fiscal Categorizer AI skill."""
    result = await conn.execute(
        select(fiscal_transactions).where(fiscal_transactions.c.id == tx_id)
    )
    tx = result.fetchone()
    if not tx:
        return {"error": "Transaction not found"}
    tx_dict = dict(tx._mapping)

    # Build input for the Fiscal Categorizer
    input_text = (
        f"{tx_dict.get('description', '')} "
        f"{tx_dict.get('montant', 0)} "
        f"{tx_dict.get('date', '')}"
    )

    ai = ClaudeAIService()
    # Load Fiscal Categorizer skill (id=2)
    skill_result = await conn.execute(
        select(ai_skills).where(ai_skills.c.id == 2)
    )
    skill_row = skill_result.fetchone()
    if not skill_row:
        return {"error": "Fiscal Categorizer skill not found"}
    skill = dict(skill_row._mapping)

    classification = await ai.run_skill(skill, input_text)

    classified: dict[str, Any] = {}
    if isinstance(classification.get("data"), dict):
        classified = classification["data"]
    elif isinstance(classification.get("data"), str):
        cleaned = re.sub(
            r"^```(?:json)?\s*", "", classification["data"].strip()
        )
        cleaned = re.sub(r"\s*```$", "", cleaned)
        try:
            classified = json.loads(cleaned)
        except (json.JSONDecodeError, ValueError):
            pass

    if classified:
        update_data: dict[str, Any] = {}
        if classified.get("categorie_id"):
            update_data["categorie_id"] = classified["categorie_id"]
        if classified.get("type"):
            update_data["type"] = classified["type"]
        if classified.get("deductible"):
            update_data["deductible"] = classified["deductible"]
        if classified.get("tps_inclus") is not None:
            update_data["tps_inclus"] = classified["tps_inclus"]
        if classified.get("tvq_inclus") is not None:
            update_data["tvq_inclus"] = classified["tvq_inclus"]
        if classified.get("cti_reclamable") is not None:
            update_data["cti_reclamable"] = classified["cti_reclamable"]
        if classified.get("compte_debit"):
            update_data["compte_debit"] = classified["compte_debit"]
        if classified.get("confidence"):
            update_data["confidence"] = classified.get("confidence")

        if update_data:
            await conn.execute(
                update(fiscal_transactions)
                .where(fiscal_transactions.c.id == tx_id)
                .values(**update_data)
            )
            await conn.commit()

    return {"tx_id": tx_id, "classification": classified}


async def classify_all_pending(
    conn: Any,
    company_id: str | None = None,
    annee: int | None = None,
    org_id: int = 1,
) -> dict[str, Any]:
    """Batch classify all uncategorized transactions."""
    query = select(fiscal_transactions).where(
        fiscal_transactions.c.categorie_id.is_(None),
    )
    if company_id:
        query = query.where(fiscal_transactions.c.company_id == company_id)
    if annee:
        query = query.where(fiscal_transactions.c.annee == annee)

    result = await conn.execute(query)
    rows = result.fetchall()

    classified_count = 0
    errors = 0
    for row in rows:
        try:
            res = await classify_transaction_ai(conn, row.id, org_id)
            if res.get("classification"):
                classified_count += 1
            else:
                errors += 1
        except Exception as e:
            logger.error("Classification error for tx %d: %s", row.id, e)
            errors += 1

    return {"total": len(rows), "classified": classified_count, "errors": errors}


async def get_cti_rti_summary(
    conn: Any,
    company_id: str,
    annee: int,
    org_id: int = 1,
) -> dict[str, Any]:
    """Compute CTI/RTI totals from factures for a company."""
    result = await conn.execute(
        select(
            func.coalesce(func.sum(fiscal_factures.c.cti_amount), 0).label(
                "total_cti"
            ),
            func.coalesce(func.sum(fiscal_factures.c.rti_amount), 0).label(
                "total_rti"
            ),
            func.coalesce(func.sum(fiscal_factures.c.montant_tps), 0).label(
                "total_tps"
            ),
            func.coalesce(func.sum(fiscal_factures.c.montant_tvq), 0).label(
                "total_tvq"
            ),
            func.count().label("facture_count"),
        ).where(
            fiscal_factures.c.company_id == company_id,
            fiscal_factures.c.annee == annee,
        )
    )
    row = result.fetchone()
    return {
        "annee": annee,
        "company_id": company_id,
        "total_cti": round(float(row.total_cti), 2),
        "total_rti": round(float(row.total_rti), 2),
        "total_tps_paye": round(float(row.total_tps), 2),
        "total_tvq_paye": round(float(row.total_tvq), 2),
        "facture_count": row.facture_count,
    }


async def get_companies(
    conn: Any,
    org_id: int = 1,
) -> list[dict]:
    """List all fiscal companies/profiles."""
    result = await conn.execute(
        select(fiscal_companies).where(
            fiscal_companies.c.organization_id == org_id
        )
    )
    return [dict(r._mapping) for r in result.fetchall()]


async def get_company(
    conn: Any,
    company_id: str,
) -> dict | None:
    """Get a single fiscal company profile."""
    result = await conn.execute(
        select(fiscal_companies).where(fiscal_companies.c.id == company_id)
    )
    row = result.fetchone()
    return dict(row._mapping) if row else None


async def update_company(
    conn: Any,
    company_id: str,
    data: dict,
) -> dict | None:
    """Update a fiscal company profile."""
    await conn.execute(
        update(fiscal_companies)
        .where(fiscal_companies.c.id == company_id)
        .values(**data)
    )
    await conn.commit()
    return await get_company(conn, company_id)
