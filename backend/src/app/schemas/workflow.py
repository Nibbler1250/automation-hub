"""Schemas Pydantic pour l'import PDF → Workflow."""

from pydantic import BaseModel


class WorkflowStep(BaseModel):
    title: str
    instructions: str
    inputs: list[str] = []
    expected_outputs: list[str] = []
    validation_rules: list[str] = []


class WorkflowImport(BaseModel):
    title: str
    description: str = ""
    steps: list[WorkflowStep] = []
    estimated_duration: str = ""
    required_tools: list[str] = []
    safety_notes: list[str] = []


class WorkflowSaveRequest(BaseModel):
    title: str
    description: str = ""
    steps: list[WorkflowStep] = []
    project_id: int | None = None
    schedule: str | None = None
