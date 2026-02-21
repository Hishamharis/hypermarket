"""POS/Sales database models: Customer, Discount, POSSession, Sale, SaleItem, Refund."""
import uuid
import enum
from datetime import datetime

from sqlalchemy import (
    Column, String, Boolean, DateTime, Enum, ForeignKey, Text, Index,
    Numeric, Integer, JSON,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


# ── Enums ────────────────────────────────────────────────────────────
class CustomerTier(str, enum.Enum):
    STANDARD = "STANDARD"
    SILVER = "SILVER"
    GOLD = "GOLD"
    PLATINUM = "PLATINUM"


class DiscountType(str, enum.Enum):
    PERCENTAGE = "PERCENTAGE"
    FIXED_AMOUNT = "FIXED_AMOUNT"
    BOGO = "BOGO"
    CATEGORY_WIDE = "CATEGORY_WIDE"


class SessionStatus(str, enum.Enum):
    OPEN = "OPEN"
    CLOSED = "CLOSED"


class PaymentMethod(str, enum.Enum):
    CASH = "CASH"
    CARD = "CARD"
    UPI = "UPI"
    SPLIT = "SPLIT"


class SaleStatus(str, enum.Enum):
    COMPLETED = "COMPLETED"
    VOIDED = "VOIDED"
    REFUNDED = "REFUNDED"
    ON_HOLD = "ON_HOLD"


class RefundStatus(str, enum.Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    COMPLETED = "COMPLETED"


# ── Models ───────────────────────────────────────────────────────────
class Customer(Base):
    __tablename__ = "customers"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(200), nullable=False)
    phone = Column(String(20), unique=True, index=True, nullable=False)
    email = Column(String(255), nullable=True)
    loyalty_points = Column(Integer, default=0, nullable=False)
    total_lifetime_spend = Column(Numeric(12, 2), default=0, nullable=False)
    tier = Column(Enum(CustomerTier), default=CustomerTier.STANDARD, nullable=False)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    sales = relationship("Sale", back_populates="customer")


class Discount(Base):
    __tablename__ = "discounts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code = Column(String(50), unique=True, nullable=False, index=True)
    name = Column(String(200), nullable=False)
    type = Column(Enum(DiscountType), nullable=False)
    value = Column(Numeric(10, 2), nullable=False)
    minimum_cart_value = Column(Numeric(10, 2), default=0, nullable=False)
    applicable_category_id = Column(UUID(as_uuid=True), ForeignKey("categories.id"), nullable=True)
    max_uses = Column(Integer, nullable=True)
    times_used = Column(Integer, default=0, nullable=False)
    valid_from = Column(DateTime(timezone=True), nullable=False)
    valid_until = Column(DateTime(timezone=True), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)


class POSSession(Base):
    __tablename__ = "pos_sessions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    cashier_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    branch_id = Column(UUID(as_uuid=True), ForeignKey("branches.id"), nullable=False)
    opening_float = Column(Numeric(10, 2), nullable=False)
    closing_float = Column(Numeric(10, 2), nullable=True)
    expected_cash = Column(Numeric(10, 2), nullable=True)
    status = Column(Enum(SessionStatus), default=SessionStatus.OPEN, nullable=False)
    opened_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    closed_at = Column(DateTime(timezone=True), nullable=True)

    cashier = relationship("User")
    branch = relationship("Branch")
    sales = relationship("Sale", back_populates="session")


class Sale(Base):
    __tablename__ = "sales"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    invoice_number = Column(String(30), unique=True, index=True, nullable=False)
    session_id = Column(UUID(as_uuid=True), ForeignKey("pos_sessions.id"), nullable=False)
    branch_id = Column(UUID(as_uuid=True), ForeignKey("branches.id"), nullable=False)
    cashier_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    customer_id = Column(UUID(as_uuid=True), ForeignKey("customers.id"), nullable=True)
    payment_method = Column(Enum(PaymentMethod), nullable=False)
    split_details = Column(JSON, nullable=True)
    subtotal = Column(Numeric(12, 2), nullable=False)
    discount_amount = Column(Numeric(10, 2), default=0, nullable=False)
    tax_amount = Column(Numeric(10, 2), default=0, nullable=False)
    total_amount = Column(Numeric(12, 2), nullable=False)
    amount_tendered = Column(Numeric(12, 2), default=0, nullable=False)
    change_due = Column(Numeric(10, 2), default=0, nullable=False)
    loyalty_points_earned = Column(Integer, default=0, nullable=False)
    loyalty_points_redeemed = Column(Integer, default=0, nullable=False)
    status = Column(Enum(SaleStatus), default=SaleStatus.COMPLETED, nullable=False)
    hold_code = Column(String(20), unique=True, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)

    session = relationship("POSSession", back_populates="sales")
    branch = relationship("Branch")
    cashier = relationship("User")
    customer = relationship("Customer", back_populates="sales")
    items = relationship("SaleItem", back_populates="sale", cascade="all, delete-orphan")


class SaleItem(Base):
    __tablename__ = "sale_items"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sale_id = Column(UUID(as_uuid=True), ForeignKey("sales.id", ondelete="CASCADE"), nullable=False)
    product_id = Column(UUID(as_uuid=True), ForeignKey("products.id"), nullable=False)
    product_name_snapshot = Column(String(300), nullable=False)
    sku_snapshot = Column(String(20), nullable=False)
    quantity = Column(Numeric(10, 3), nullable=False)
    unit_price_snapshot = Column(Numeric(10, 2), nullable=False)
    cost_price_snapshot = Column(Numeric(10, 2), nullable=False)
    discount_percent = Column(Numeric(5, 2), default=0, nullable=False)
    tax_rate_snapshot = Column(Numeric(5, 2), nullable=False)
    line_subtotal = Column(Numeric(10, 2), nullable=False)
    line_tax = Column(Numeric(10, 2), nullable=False)
    line_total = Column(Numeric(10, 2), nullable=False)

    sale = relationship("Sale", back_populates="items")
    product = relationship("Product")


class Refund(Base):
    __tablename__ = "refunds"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    original_sale_id = Column(UUID(as_uuid=True), ForeignKey("sales.id"), nullable=False)
    cashier_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    approved_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    items = Column(JSON, nullable=False)  # [{sale_item_id, quantity, reason}]
    refund_amount = Column(Numeric(10, 2), nullable=False)
    payment_method = Column(Enum(PaymentMethod), nullable=False)
    reason = Column(Text, nullable=False)
    status = Column(Enum(RefundStatus), default=RefundStatus.PENDING, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    original_sale = relationship("Sale")
    cashier = relationship("User", foreign_keys=[cashier_id])
    approver = relationship("User", foreign_keys=[approved_by])
