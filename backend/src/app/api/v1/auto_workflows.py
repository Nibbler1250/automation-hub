"""Endpoints pour l'import PDF → Workflow structuré."""

import base64
import json
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncConnection

from app.api.deps import get_tenant_conn, require_permission
from app.core.response import api_response
from app.schemas.workflow import WorkflowSaveRequest
from app.services import automation_service
from app.services.claude_ai import get_claude_ai_service

router = APIRouter(prefix="/auto/workflows", tags=["auto-workflows"])

# Taille max PDF : 10 MB
MAX_PDF_SIZE = 10 * 1024 * 1024

SYSTEM_PROMPT = """Tu es un expert en analyse de procédures et workflows.
Analyse le document PDF fourni et extrais un workflow structuré.

Retourne UNIQUEMENT un JSON valide avec ce format exact:
{
    "title": "Titre du workflow",
    "description": "Description courte",
    "steps": [
        {
            "title": "Titre de l'étape",
            "instructions": "Instructions détaillées",
            "inputs": ["input1", "input2"],
            "expected_outputs": ["output attendu"],
            "validation_rules": ["règle de validation"]
        }
    ],
    "estimated_duration": "30 minutes",
    "required_tools": ["outil1", "outil2"],
    "safety_notes": ["note de sécurité"]
}

Sois précis et structuré. Chaque étape doit être actionnable."""

USER_PROMPT = (
    "Analyse ce document et extrais toutes les étapes "
    "de la procédure en un workflow structuré JSON."
)


@router.post("/import-pdf", response_model=dict[str, Any])
async def import_pdf_workflow(
    file: UploadFile = File(...),
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("workflows:write")),
) -> dict[str, Any]:
    """Importe un PDF et le convertit en workflow structuré via Claude."""
    # Validation du fichier
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Seuls les fichiers PDF sont acceptés",
        )

    content = await file.read()

    # Vérifier les magic bytes PDF
    if not content[:5].startswith(b"%PDF-"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Le fichier n'est pas un PDF valide",
        )

    if len(content) > MAX_PDF_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Le fichier dépasse la limite de 10 MB",
        )

    # Encoder en base64
    pdf_b64 = base64.standard_b64encode(content).decode("utf-8")

    # Appeler Claude Vision
    ai_service = get_claude_ai_service()
    result = await ai_service.run_document_prompt(
        document_base64=pdf_b64,
        media_type="application/pdf",
        system_prompt=SYSTEM_PROMPT,
        user_prompt=USER_PROMPT,
    )

    if result.get("error"):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Erreur Claude API: {result['error']}",
        )

    return api_response(
        {
            "workflow": result["data"],
            "tokens_used": result.get("tokens_used", 0),
            "filename": file.filename,
        }
    )


@router.post("/save", response_model=dict[str, Any])
async def save_workflow(
    data: WorkflowSaveRequest,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("workflows:write")),
) -> dict[str, Any]:
    """Sauvegarde un workflow analysé comme automation."""
    automation_data = {
        "name": data.title,
        "automation_type": "workflow",
        "config": json.dumps(
            {
                "steps": [s.model_dump() for s in data.steps],
                "description": data.description,
            }
        ),
        "schedule": data.schedule,
        "project_id": data.project_id,
    }
    automation = await automation_service.create_automation(
        conn, automation_data
    )
    return api_response(automation)


@router.get("", response_model=dict[str, Any])
async def list_workflows(
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(require_permission("workflows:read")),
) -> dict[str, Any]:
    """Liste les workflows importés (automations type=workflow)."""
    automations = await automation_service.get_automations(
        conn, automation_type="workflow"
    )
    return api_response(automations)
