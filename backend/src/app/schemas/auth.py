"""Schemas Pydantic pour l'authentification."""

from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=200)


class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    display_name: str | None = None
    is_active: bool = True


class OrgResponse(BaseModel):
    id: int
    name: str
    slug: str
    role: str


class MeResponse(BaseModel):
    user: UserResponse
    organizations: list[OrgResponse] = []
    current_org: OrgResponse | None = None


class RegisterRequest(BaseModel):
    username: str = Field(
        min_length=3,
        max_length=50,
        pattern=r"^[a-zA-Z0-9_-]+$",
    )
    email: EmailStr
    password: str = Field(min_length=8, max_length=200)
    display_name: str | None = Field(
        None, max_length=100
    )
