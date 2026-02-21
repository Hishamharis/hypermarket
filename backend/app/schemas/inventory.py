"""Pydantic v2 schemas for inventory management."""
from datetime import datetime
from decimal import Decimal
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field, ConfigDict


# ── Category ─────────────────────────────────────────────────────────
class CategoryCreate(BaseModel):
    # strict=True removed for JSON coercion
    name: str = Field(..., min_length=1, max_length=200)
    slug: str = Field(..., min_length=1, max_length=200)
    parent_id: Optional[UUID] = None
    image_url: Optional[str] = None


class CategoryUpdate(BaseModel):
    # strict=True removed for JSON coercion
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    slug: Optional[str] = Field(None, min_length=1, max_length=200)
    parent_id: Optional[UUID] = None
    image_url: Optional[str] = None
    is_active: Optional[bool] = None


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    slug: str
    parent_id: Optional[UUID]
    image_url: Optional[str]
    is_active: bool


# ── Supplier ─────────────────────────────────────────────────────────
class SupplierCreate(BaseModel):
    # strict=True removed for JSON coercion
    name: str = Field(..., min_length=1, max_length=200)
    contact_person: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    payment_terms: Optional[str] = None
    lead_time_days: Optional[int] = None


class SupplierUpdate(BaseModel):
    # strict=True removed for JSON coercion
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    contact_person: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    payment_terms: Optional[str] = None
    lead_time_days: Optional[int] = None
    is_active: Optional[bool] = None


class SupplierOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    contact_person: Optional[str]
    phone: Optional[str]
    email: Optional[str]
    address: Optional[str]
    payment_terms: Optional[str]
    lead_time_days: Optional[int]
    is_active: bool
    created_at: datetime


# ── Product ──────────────────────────────────────────────────────────
class ProductCreate(BaseModel):
    # strict=True removed for JSON coercion
    name: str = Field(..., min_length=1, max_length=300)
    category_id: UUID
    supplier_id: Optional[UUID] = None
    description: Optional[str] = None
    unit: str = Field(default="PCS", pattern="^(PCS|KG|LITRE|PACK|BOX)$")
    cost_price: Decimal = Field(..., ge=0, decimal_places=2)
    selling_price: Decimal = Field(..., ge=0, decimal_places=2)
    tax_rate: Decimal = Field(default=Decimal("0"), ge=0, decimal_places=2)
    image_url: Optional[str] = None
    initial_stock: Decimal = Field(default=Decimal("0"), ge=0)
    reorder_level: Decimal = Field(default=Decimal("10"), ge=0)
    reorder_quantity: Decimal = Field(default=Decimal("50"), ge=0)


class ProductUpdate(BaseModel):
    # strict=True removed for JSON coercion
    name: Optional[str] = Field(None, min_length=1, max_length=300)
    category_id: Optional[UUID] = None
    supplier_id: Optional[UUID] = None
    description: Optional[str] = None
    unit: Optional[str] = Field(None, pattern="^(PCS|KG|LITRE|PACK|BOX)$")
    cost_price: Optional[Decimal] = Field(None, ge=0)
    selling_price: Optional[Decimal] = Field(None, ge=0)
    tax_rate: Optional[Decimal] = Field(None, ge=0)
    image_url: Optional[str] = None
    is_active: Optional[bool] = None


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    sku: str
    barcode: str
    category_id: UUID
    supplier_id: Optional[UUID]
    description: Optional[str]
    unit: str
    cost_price: Decimal
    selling_price: Decimal
    tax_rate: Decimal
    image_url: Optional[str]
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ProductWithStock(ProductOut):
    stock_quantity: Decimal = Decimal("0")
    reorder_level: Decimal = Decimal("10")
    category_name: Optional[str] = None
    supplier_name: Optional[str] = None


# ── Inventory ────────────────────────────────────────────────────────
class InventoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    product_id: UUID
    branch_id: UUID
    quantity: Decimal
    reorder_level: Decimal
    reorder_quantity: Decimal
    last_updated: Optional[datetime]


class StockAdjustment(BaseModel):
    # strict=True removed for JSON coercion
    product_id: UUID
    quantity_change: Decimal
    reason: str = Field(..., min_length=1, max_length=500)


class StockMovementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    product_id: UUID
    branch_id: UUID
    movement_type: str
    quantity_change: Decimal
    quantity_before: Decimal
    quantity_after: Decimal
    reference_id: Optional[str]
    reference_type: Optional[str]
    notes: Optional[str]
    user_id: UUID
    timestamp: datetime


class InventoryValuation(BaseModel):
    product_id: UUID
    product_name: str
    sku: str
    quantity: Decimal
    cost_price: Decimal
    selling_price: Decimal
    value_at_cost: Decimal
    value_at_retail: Decimal
    potential_profit: Decimal


# ── Purchase Order ───────────────────────────────────────────────────
class POItemCreate(BaseModel):
    # strict=True removed for JSON coercion
    product_id: UUID
    quantity_ordered: Decimal = Field(..., gt=0)
    cost_price_at_time: Decimal = Field(..., ge=0)


class POCreate(BaseModel):
    # strict=True removed for JSON coercion
    supplier_id: UUID
    notes: Optional[str] = None
    expected_at: Optional[datetime] = None
    items: list[POItemCreate] = Field(..., min_length=1)


class POItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    product_id: UUID
    quantity_ordered: Decimal
    quantity_received: Decimal
    cost_price_at_time: Decimal


class POOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    po_number: str
    supplier_id: UUID
    branch_id: UUID
    status: str
    notes: Optional[str]
    total_amount: Decimal
    created_by: UUID
    created_at: datetime
    expected_at: Optional[datetime]
    received_at: Optional[datetime]
    items: list[POItemOut] = []


class ReceiveItem(BaseModel):
    # strict=True removed for JSON coercion
    item_id: UUID
    quantity_received: Decimal = Field(..., ge=0)


class ReceiveGoods(BaseModel):
    # strict=True removed for JSON coercion
    items: list[ReceiveItem] = Field(..., min_length=1)


# ── Stock Transfer ───────────────────────────────────────────────────
class TransferItemInput(BaseModel):
    product_id: UUID
    quantity: Decimal = Field(..., gt=0)


class TransferCreate(BaseModel):
    # strict=True removed for JSON coercion
    from_branch_id: UUID
    to_branch_id: UUID
    items: list[TransferItemInput] = Field(..., min_length=1)
    notes: Optional[str] = None


class TransferOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    from_branch_id: UUID
    to_branch_id: UUID
    status: str
    items: list[dict]
    notes: Optional[str]
    requested_by: UUID
    approved_by: Optional[UUID]
    created_at: datetime
    completed_at: Optional[datetime]


# ── Stock Alert ──────────────────────────────────────────────────────
class StockAlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    product_id: UUID
    branch_id: UUID
    inventory_quantity: Decimal
    reorder_level: Decimal
    status: str
    created_at: datetime
    acknowledged_by: Optional[UUID]


# ── Pagination ───────────────────────────────────────────────────────
class PaginatedProducts(BaseModel):
    items: list[ProductWithStock]
    total: int
    page: int
    limit: int
    pages: int


class PaginatedMovements(BaseModel):
    items: list[StockMovementOut]
    total: int
    page: int
    limit: int
    pages: int


class PaginatedPOs(BaseModel):
    items: list[POOut]
    total: int
    page: int
    limit: int
    pages: int
