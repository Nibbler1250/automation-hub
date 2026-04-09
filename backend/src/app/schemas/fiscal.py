"""Pydantic schemas for the fiscal tracker module."""

from pydantic import BaseModel, Field


class TransactionCreate(BaseModel):
    """Schema for creating a fiscal transaction."""

    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    montant: float
    description: str
    categorie_id: str | None = None
    type: str | None = None
    deductible: str = "non"
    source: str = "manuel"
    source_ref: str | None = None
    note: str | None = None


class TransactionUpdate(BaseModel):
    """Schema for updating a fiscal transaction."""

    categorie_id: str | None = None
    type: str | None = None
    deductible: str | None = None
    note: str | None = None


class FactureCreate(BaseModel):
    """Schema for creating a facture (invoice)."""

    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    description: str
    montant: float
    categorie: str
    deductible: str
    fournisseur: str | None = None
    note: str | None = None
