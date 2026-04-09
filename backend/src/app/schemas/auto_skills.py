"""Pydantic schemas for automation hub AI skills."""

from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field


class SkillBase(BaseModel):
    """Base skill schema."""

    name: Annotated[str, Field(min_length=1, max_length=100)]
    description: str | None = None
    model: Annotated[str, Field(min_length=1, max_length=100)]
    system_prompt: str
    user_prompt_template: str
    output_format: str = "text"
    max_tokens: int = 1024
    temperature: float = 0.7


class SkillCreate(SkillBase):
    """Schema for creating a skill."""

    example_input: str | None = None
    example_output: str | None = None


class SkillUpdate(BaseModel):
    """Schema for updating a skill."""

    name: str | None = None
    description: str | None = None
    model: str | None = None
    system_prompt: str | None = None
    user_prompt_template: str | None = None
    output_format: str | None = None
    max_tokens: int | None = None
    temperature: float | None = None
    example_input: str | None = None
    example_output: str | None = None


class SkillResponse(SkillBase):
    """Schema for skill response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    example_input: str | None = None
    example_output: str | None = None
    created_at: datetime
    updated_at: datetime | None = None


class SkillTestRequest(BaseModel):
    """Schema for testing a skill."""

    input_text: str


class SkillTestResponse(BaseModel):
    """Schema for skill test result."""

    output: str | dict[str, Any]
    model_used: str
    tokens_used: int
