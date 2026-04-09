"""Automation Hub - AI Skill management API endpoints."""

import base64
import json
import re
from typing import Any

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
    status,
)
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncConnection

from app.api.deps import get_tenant_conn, require_permission
from app.core.response import api_response
from app.services import skill_service

router = APIRouter(prefix="/auto/skills", tags=["auto-skills"])


class SkillCreate(BaseModel):
    """Schema for creating a skill."""

    name: str
    description: str | None = None
    model: str = "claude-haiku-4-5-20251001"
    skill_type: str = "prompt"
    system_prompt: str | None = None
    user_prompt_template: str
    output_format: str = "text"
    max_tokens: int = 1024
    temperature: str = "0.0"
    example_input: str | None = None
    example_output: str | None = None
    preprocessing: str | None = None
    postprocessing: str | None = None
    few_shot_examples: str | None = None
    output_schema: str | None = None
    tags: str | None = None


class SkillUpdate(BaseModel):
    """Schema for updating a skill."""

    name: str | None = None
    description: str | None = None
    model: str | None = None
    skill_type: str | None = None
    system_prompt: str | None = None
    user_prompt_template: str | None = None
    output_format: str | None = None
    max_tokens: int | None = None
    temperature: str | None = None
    example_input: str | None = None
    example_output: str | None = None
    preprocessing: str | None = None
    postprocessing: str | None = None
    few_shot_examples: str | None = None
    output_schema: str | None = None
    tags: str | None = None


class SkillTestInput(BaseModel):
    """Schema for testing a skill."""

    input_text: str


# ----------------------------------------------------------------
# CRUD endpoints
# ----------------------------------------------------------------


@router.get("", response_model=dict[str, Any])
async def list_skills(
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> dict[str, Any]:
    """List all skills."""
    skills = await skill_service.get_skills(conn)
    return api_response(skills)


@router.get("/{skill_id}", response_model=dict[str, Any])
async def get_skill(
    skill_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
) -> dict[str, Any]:
    """Get a skill by ID."""
    skill = await skill_service.get_skill(conn, skill_id)
    if not skill:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Skill not found",
        )
    return api_response(skill)


@router.post(
    "",
    response_model=dict[str, Any],
    status_code=status.HTTP_201_CREATED,
)
async def create_skill(
    data: SkillCreate,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(
        require_permission("skills:write")
    ),
) -> dict[str, Any]:
    """Create a new skill."""
    skill = await skill_service.create_skill(
        conn, data.model_dump()
    )
    return api_response(skill)


@router.patch("/{skill_id}", response_model=dict[str, Any])
async def update_skill(
    skill_id: int,
    data: SkillUpdate,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(
        require_permission("skills:write")
    ),
) -> dict[str, Any]:
    """Update a skill."""
    updated = await skill_service.update_skill(
        conn,
        skill_id,
        data.model_dump(exclude_unset=True),
    )
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Skill not found",
        )
    return api_response(updated)


@router.delete(
    "/{skill_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_skill(
    skill_id: int,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(
        require_permission("skills:write")
    ),
) -> None:
    """Delete a skill."""
    deleted = await skill_service.delete_skill(conn, skill_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Skill not found",
        )


@router.post(
    "/{skill_id}/test",
    response_model=dict[str, Any],
)
async def test_skill(
    skill_id: int,
    data: SkillTestInput,
    conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(
        require_permission("skills:execute")
    ),
) -> dict[str, Any]:
    """Test a skill with sample input text."""
    skill = await skill_service.get_skill(conn, skill_id)
    if not skill:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Skill not found",
        )
    try:
        result = await skill_service.test_skill(
            conn, skill_id, data.input_text
        )
        return api_response(result)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to test skill: {e}",
        )


# ----------------------------------------------------------------
# Skill Fabricator — AI-assisted skill generation
# ----------------------------------------------------------------

FABRICATOR_SYSTEM = (
    "Tu es un expert en creation de skills AI pour un "
    "systeme d'automatisation.\n"
    "On te donne une description (et optionnellement une "
    "image/document d'exemple) de ce que le skill doit "
    "faire.\n"
    "Tu dois generer un skill complet au format JSON:\n\n"
    "- name: nom court\n"
    "- description: une ligne\n"
    "- skill_type: prompt|classifier|extractor|"
    "multi_step|chain\n"
    "- model: claude-haiku-4-5-20251001 par defaut\n"
    "- system_prompt: prompt systeme detaille\n"
    "- user_prompt_template: template avec {{context}}\n"
    "- output_format: text|json|markdown\n"
    "- max_tokens: 1024-4096\n"
    "- temperature: '0.0' a '0.7'\n"
    "- preprocessing: objet optionnel (truncate, "
    "inject_date, format, extract_fields)\n"
    "- postprocessing: objet optionnel (extract_json, "
    "strip_markdown, validate_schema)\n"
    "- few_shot_examples: [{input, output}] (1-3)\n"
    "- output_schema: JSON schema optionnel\n"
    "- tags: tableau de tags\n\n"
    "Si une image/document est fourni, analyse-le pour "
    "comprendre le format d'entree attendu et genere des "
    "few-shot examples realistes bases sur ce document.\n\n"
    "Le system_prompt doit etre detaille: role, format de "
    "sortie, cas limites, ton et style.\n\n"
    "Reponds UNIQUEMENT avec le JSON brut, sans "
    "backticks ni texte."
)

ALLOWED_MEDIA = {
    "image/png": "image/png",
    "image/jpeg": "image/jpeg",
    "image/webp": "image/webp",
    "image/gif": "image/gif",
    "application/pdf": "application/pdf",
}


def _parse_fabricator_response(raw: Any) -> dict:
    """Parse Claude response, stripping markdown fences."""
    if isinstance(raw, dict):
        return raw
    if not isinstance(raw, str):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI returned unexpected type",
        )
    cleaned = re.sub(
        r"^```(?:json)?\s*", "", raw.strip()
    )
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI returned invalid JSON",
        )


@router.post(
    "/fabricate",
    response_model=dict[str, Any],
)
async def fabricate_skill(
    description: str = Form(...),
    file: UploadFile | None = File(None),
    _conn: AsyncConnection = Depends(get_tenant_conn),
    _auth: dict = Depends(
        require_permission("skills:write")
    ),
) -> dict[str, Any]:
    """Generate a skill definition from a description.

    Optionally accepts an image/PDF as example document.
    Claude Vision analyses the document to generate
    realistic few-shot examples and extraction rules.
    """
    from app.services.claude_ai import ClaudeAIService

    # Build message content
    content: list[dict[str, Any]] = []

    # If file provided, encode and add as image block
    if file and file.content_type:
        media = ALLOWED_MEDIA.get(file.content_type)
        if not media:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Type {file.content_type} non supporte."
                    " Utiliser PNG, JPG, WEBP, GIF ou PDF."
                ),
            )
        data = await file.read()
        b64 = base64.b64encode(data).decode()
        content.append({
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": media,
                "data": b64,
            },
        })

    content.append({
        "type": "text",
        "text": (
            "Description du skill a creer:\n\n"
            f"{description}"
        ),
    })

    ai = ClaudeAIService()

    # Use vision-capable model if file attached
    model = (
        "claude-sonnet-4-5-20241022"
        if file
        else "claude-haiku-4-5-20251001"
    )

    import anthropic

    api_key = None  # uses env var
    client = (
        anthropic.AsyncAnthropic(api_key=api_key)
        if api_key
        else ai.client
    )

    try:
        response = await client.messages.create(
            model=model,
            max_tokens=4096,
            temperature=0.3,
            system=FABRICATOR_SYSTEM,
            messages=[{"role": "user", "content": content}],
        )
    except anthropic.APIError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Claude API error: {e}",
        )

    result_text = response.content[0].text
    parsed = _parse_fabricator_response(result_text)
    return api_response(parsed)
