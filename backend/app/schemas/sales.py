"""Pydantic v2 schemas for POS/Sales."""
from datetime import datetime
from decimal import Decimal
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field, ConfigDict


# ── Customer ─────────────────────────────────────────────────────────
class CustomerCreate(BaseModel):
    # strict=True removed for JSON coercion
    name: str = Field(..., min_length=1, max_length=200)
    phone: str = Field(..., min_length=7, max_length=20)
    email: Optional[str] = None
    notes: Optional[str] = None


class CustomerUpdate(BaseModel):
    # strict=True removed for JSON coercion
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    phone: Optional[str] = None
    email: Optional[str] = None
    notes: Optional[str] = None


class CustomerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    phone: str
    email: Optional[str]
    loyalty_points: int
    total_lifetime_spend: Decimal
    tier: str
    notes: Optional[str]
    created_at: datetime


# ── POS Session ──────────────────────────────────────────────────────
class SessionOpen(BaseModel):
    # strict=True removed for JSON coercion
    opening_float: Decimal = Field(..., ge=0)


class SessionClose(BaseModel):
    # strict=True removed for JSON coercion
    closing_float: Decimal = Field(..., ge=0)


class SessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    cashier_id: UUID
    branch_id: UUID
    opening_float: Decimal
    closing_float: Optional[Decimal]
    expected_cash: Optional[Decimal]
    status: str
    opened_at: datetime
    closed_at: Optional[datetime]


# ── Checkout ─────────────────────────────────────────────────────────
class CheckoutItem(BaseModel):
    # strict=True removed for JSON coercion
    product_id: UUID
    quantity: Decimal = Field(..., gt=0)


class SplitDetails(BaseModel):
    cash: Decimal = Field(default=Decimal("0"), ge=0)
    card: Decimal = Field(default=Decimal("0"), ge=0)
    upi: Decimal = Field(default=Decimal("0"), ge=0)


class CheckoutRequest(BaseModel):
    # strict=True removed for JSON coercion
    items: list[CheckoutItem] = Field(..., min_length=1)
    customer_id: Optional[UUID] = None
    discount_code: Optional[str] = None
    loyalty_points_to_redeem: int = Field(default=0, ge=0)
    payment_method: str = Field(..., pattern="^(CASH|CARD|UPI|SPLIT)$")
    split_details: Optional[SplitDetails] = None
    amount_tendered: Decimal = Field(default=Decimal("0"), ge=0)
    hold_code: Optional[str] = None


# ── Sale Item ────────────────────────────────────────────────────────
class SaleItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    product_id: UUID
    product_name_snapshot: str
    sku_snapshot: str
    quantity: Decimal
    unit_price_snapshot: Decimal
    cost_price_snapshot: Decimal
    discount_percent: Decimal
    tax_rate_snapshot: Decimal
    line_subtotal: Decimal
    line_tax: Decimal
    line_total: Decimal


# ── Sale ─────────────────────────────────────────────────────────────
class SaleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    invoice_number: str
    session_id: UUID
    branch_id: UUID
    cashier_id: UUID
    customer_id: Optional[UUID]
    payment_method: str
    split_details: Optional[dict]
    subtotal: Decimal
    discount_amount: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    amount_tendered: Decimal
    change_due: Decimal
    loyalty_points_earned: int
    loyalty_points_redeemed: int
    status: str
    hold_code: Optional[str]
    notes: Optional[str]
    created_at: datetime
    items: list[SaleItemOut] = []


# ── Refund ───────────────────────────────────────────────────────────
class RefundItemInput(BaseModel):
    sale_item_id: UUID
    quantity: Decimal = Field(..., gt=0)
    reason: str = Field(..., min_length=1)


class RefundRequest(BaseModel):
    # strict=True removed for JSON coercion
    items: list[RefundItemInput] = Field(..., min_length=1)
    payment_method: str = Field(default="ORIGINAL_METHOD")
    reason: str = Field(..., min_length=1)


class RefundOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    original_sale_id: UUID
    cashier_id: UUID
    approved_by: Optional[UUID]
    items: list[dict]
    refund_amount: Decimal
    payment_method: str
    reason: str
    status: str
    created_at: datetime


# ── Discount Validation ─────────────────────────────────────────────
class DiscountValidateRequest(BaseModel):
    # strict=True removed for JSON coercion
    code: str = Field(..., min_length=1)
    cart_total: Decimal = Field(..., ge=0)


class DiscountValidateResponse(BaseModel):
    id: UUID
    code: str
    name: str
    type: str
    value: Decimal
    is_valid: bool
    message: str


# ── Hold Cart ────────────────────────────────────────────────────────
class HoldCartRequest(BaseModel):
    # strict=True removed for JSON coercion
    items: list[CheckoutItem]
    customer_id: Optional[UUID] = None
    notes: Optional[str] = None


class HoldCartResponse(BaseModel):
    hold_code: str
    expires_in_seconds: int


# ── Pagination ───────────────────────────────────────────────────────
class PaginatedSales(BaseModel):
    items: list[SaleOut]
    total: int
    page: int
    limit: int
    pages: int
