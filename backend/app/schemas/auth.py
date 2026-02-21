"""Pydantic v2 schemas for authentication and user management."""
from datetime import datetime
from uuid import UUID
from typing import Optional

from pydantic import BaseModel, EmailStr, Field, ConfigDict


# ── Auth Request/Response Schemas ────────────────────────────────────
class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=50)
    password: str = Field(..., min_length=1)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: "UserOut"


class RefreshResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ── User Schemas ─────────────────────────────────────────────────────
class UserBase(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr
    full_name: str = Field(..., min_length=1, max_length=200)
    role: str = Field(..., pattern="^(SUPERADMIN|MANAGER|STOCK_CLERK|CASHIER)$")
    branch_id: Optional[UUID] = None


class UserCreate(UserBase):
    password: str = Field(..., min_length=8, max_length=128)


class UserUpdate(BaseModel):
    full_name: Optional[str] = Field(None, min_length=1, max_length=200)
    email: Optional[EmailStr] = None
    role: Optional[str] = Field(None, pattern="^(SUPERADMIN|MANAGER|STOCK_CLERK|CASHIER)$")
    is_active: Optional[bool] = None
    branch_id: Optional[UUID] = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    username: str
    email: str
    full_name: str
    role: str
    is_active: bool
    branch_id: Optional[UUID]
    created_at: datetime
    updated_at: datetime
    last_login: Optional[datetime]


class PasswordReset(BaseModel):
    new_password: str = Field(..., min_length=8, max_length=128)


# ── Branch Schemas ───────────────────────────────────────────────────
class BranchCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    address: Optional[str] = None
    phone: Optional[str] = None
    currency_code: str = Field(default="USD", max_length=3)


class BranchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    address: Optional[str]
    phone: Optional[str]
    currency_code: str
    is_active: bool
    created_at: datetime


# ── Paginated Response ───────────────────────────────────────────────
class PaginatedUsers(BaseModel):
    items: list[UserOut]
    total: int
    page: int
    limit: int
    pages: int


# Forward ref resolution
TokenResponse.model_rebuild()
