"""POS API routes — session management, checkout, hold/resume, sales lookup, refunds."""
import json
import math
import secrets
from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_roles
from app.core.redis import get_redis
from app.models.auth import User, UserRole, AuditAction, AuditLog
from app.models.inventory import Inventory, StockMovement, MovementType
from app.models.sales import (
    POSSession, Sale, SaleItem, Customer, Refund, SaleStatus,
    SessionStatus, PaymentMethod, RefundStatus,
)
from app.schemas.sales import (
    SessionOpen, SessionClose, SessionOut,
    CheckoutRequest, SaleOut,
    CustomerCreate, CustomerUpdate, CustomerOut,
    RefundRequest, RefundOut,
    DiscountValidateRequest, DiscountValidateResponse,
    HoldCartRequest, HoldCartResponse,
    PaginatedSales,
)
from app.services.pos_service import CheckoutService

logger = structlog.get_logger()
router = APIRouter()

HOLD_TTL = 3600  # Cart hold: 1 hour


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# POS Session Management
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@router.post("/sessions/open", response_model=SessionOut)
async def open_session(
    body: SessionOpen,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.CASHIER, UserRole.MANAGER, UserRole.SUPERADMIN)),
):
    """Open a new POS session (cash drawer)."""
    if not current_user.branch_id:
        raise HTTPException(status_code=400, detail="User must be assigned to a branch")

    # Check for existing open session
    result = await db.execute(
        select(POSSession).where(
            POSSession.cashier_id == current_user.id,
            POSSession.status == SessionStatus.OPEN,
        )
    )
    if result.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="You already have an open session")

    session = POSSession(
        cashier_id=current_user.id,
        branch_id=current_user.branch_id,
        opening_float=body.opening_float,
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return SessionOut.model_validate(session)


@router.get("/sessions/current", response_model=SessionOut)
async def get_current_session(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get the cashier's current open session."""
    result = await db.execute(
        select(POSSession).where(
            POSSession.cashier_id == current_user.id,
            POSSession.status == SessionStatus.OPEN,
        )
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="No open session found")
    return SessionOut.model_validate(session)


@router.post("/sessions/{session_id}/close", response_model=SessionOut)
async def close_session(
    session_id: UUID,
    body: SessionClose,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.CASHIER, UserRole.MANAGER, UserRole.SUPERADMIN)),
):
    """Close a POS session with closing float."""
    result = await db.execute(select(POSSession).where(POSSession.id == session_id))
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.cashier_id != current_user.id and current_user.role not in (UserRole.MANAGER, UserRole.SUPERADMIN):
        raise HTTPException(status_code=403, detail="Not your session")
    if session.status == SessionStatus.CLOSED:
        raise HTTPException(status_code=400, detail="Session already closed")

    # Calculate expected cash
    sales_result = await db.execute(
        select(func.sum(Sale.total_amount)).where(
            Sale.session_id == session.id,
            Sale.payment_method == PaymentMethod.CASH,
            Sale.status == SaleStatus.COMPLETED,
        )
    )
    cash_sales = sales_result.scalar() or Decimal("0")
    session.expected_cash = session.opening_float + cash_sales
    session.closing_float = body.closing_float
    session.status = SessionStatus.CLOSED
    session.closed_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(session)
    return SessionOut.model_validate(session)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Checkout
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@router.post("/checkout", response_model=SaleOut, status_code=status.HTTP_201_CREATED)
async def checkout(
    body: CheckoutRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.CASHIER, UserRole.MANAGER, UserRole.SUPERADMIN)),
):
    """Process a complete checkout."""
    # Get active session
    session_result = await db.execute(
        select(POSSession).where(
            POSSession.cashier_id == current_user.id,
            POSSession.status == SessionStatus.OPEN,
        )
    )
    session = session_result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=400, detail="No open POS session. Open a session first.")

    try:
        service = CheckoutService(db)
        sale = await service.process_checkout(body, current_user, session)

        # Reload with items
        result = await db.execute(
            select(Sale).options(selectinload(Sale.items)).where(Sale.id == sale.id)
        )
        sale = result.scalar_one()
        return SaleOut.model_validate(sale)

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Hold/Resume Cart (Redis-based)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@router.post("/hold", response_model=HoldCartResponse)
async def hold_cart(
    body: HoldCartRequest,
    current_user: User = Depends(require_roles(UserRole.CASHIER, UserRole.MANAGER, UserRole.SUPERADMIN)),
):
    """Hold a cart in Redis for later retrieval."""
    hold_code = f"HOLD-{secrets.token_urlsafe(6).upper()}"
    redis = await get_redis()
    cart_data = {
        "items": [{"product_id": str(i.product_id), "quantity": str(i.quantity)} for i in body.items],
        "customer_id": str(body.customer_id) if body.customer_id else None,
        "notes": body.notes,
        "cashier_id": str(current_user.id),
    }
    await redis.set(f"hold:{hold_code}", json.dumps(cart_data), ex=HOLD_TTL)
    return HoldCartResponse(hold_code=hold_code, expires_in_seconds=HOLD_TTL)


@router.get("/hold/{hold_code}")
async def retrieve_hold(
    hold_code: str,
    current_user: User = Depends(get_current_user),
):
    """Retrieve a held cart from Redis."""
    redis = await get_redis()
    data = await redis.get(f"hold:{hold_code}")
    if not data:
        raise HTTPException(status_code=404, detail="Hold not found or expired")
    return json.loads(data)


@router.delete("/hold/{hold_code}")
async def delete_hold(
    hold_code: str,
    current_user: User = Depends(get_current_user),
):
    redis = await get_redis()
    await redis.delete(f"hold:{hold_code}")
    return {"detail": "Hold removed"}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Sales Lookup
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@router.get("/sales", response_model=PaginatedSales)
async def list_sales(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    date_from: str | None = None,
    date_to: str | None = None,
    cashier_id: UUID | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = select(Sale).options(selectinload(Sale.items))

    if current_user.branch_id and current_user.role != UserRole.SUPERADMIN:
        query = query.where(Sale.branch_id == current_user.branch_id)
    if cashier_id:
        query = query.where(Sale.cashier_id == cashier_id)
    if date_from:
        query = query.where(Sale.created_at >= datetime.fromisoformat(date_from))
    if date_to:
        query = query.where(Sale.created_at <= datetime.fromisoformat(date_to))

    count_q = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_q)).scalar() or 0

    query = query.order_by(Sale.created_at.desc()).offset((page - 1) * limit).limit(limit)
    result = await db.execute(query)
    sales = result.scalars().unique().all()

    return PaginatedSales(
        items=[SaleOut.model_validate(s) for s in sales],
        total=total, page=page, limit=limit,
        pages=math.ceil(total / limit) if total > 0 else 1,
    )


@router.get("/sales/{sale_id}", response_model=SaleOut)
async def get_sale(
    sale_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Sale).options(selectinload(Sale.items)).where(Sale.id == sale_id)
    )
    sale = result.scalar_one_or_none()
    if not sale:
        raise HTTPException(status_code=404, detail="Sale not found")
    return SaleOut.model_validate(sale)


@router.get("/sales/invoice/{invoice_number}", response_model=SaleOut)
async def get_sale_by_invoice(
    invoice_number: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Sale).options(selectinload(Sale.items)).where(Sale.invoice_number == invoice_number)
    )
    sale = result.scalar_one_or_none()
    if not sale:
        raise HTTPException(status_code=404, detail="Sale not found")
    return SaleOut.model_validate(sale)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Void Sale
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@router.post("/sales/{sale_id}/void", response_model=SaleOut)
async def void_sale(
    sale_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.MANAGER, UserRole.SUPERADMIN)),
):
    """Void a sale and restore inventory."""
    result = await db.execute(
        select(Sale).options(selectinload(Sale.items)).where(Sale.id == sale_id)
    )
    sale = result.scalar_one_or_none()
    if not sale:
        raise HTTPException(status_code=404, detail="Sale not found")
    if sale.status != SaleStatus.COMPLETED:
        raise HTTPException(status_code=400, detail="Only completed sales can be voided")

    sale.status = SaleStatus.VOIDED

    # Restore inventory
    for item in sale.items:
        inv_result = await db.execute(
            select(Inventory).where(
                Inventory.product_id == item.product_id,
                Inventory.branch_id == sale.branch_id,
            )
        )
        inv = inv_result.scalar_one_or_none()
        if inv:
            qty_before = inv.quantity
            inv.quantity += item.quantity
            db.add(StockMovement(
                product_id=item.product_id, branch_id=sale.branch_id,
                movement_type=MovementType.RETURN,
                quantity_change=item.quantity,
                quantity_before=qty_before, quantity_after=inv.quantity,
                reference_id=str(sale.id), reference_type="void",
                user_id=current_user.id, notes=f"Void sale #{sale.invoice_number}",
            ))

    # Audit
    db.add(AuditLog(
        user_id=current_user.id, action=AuditAction.VOIDED,
        target_table="sales", target_id=str(sale.id),
        after_state={"status": "VOIDED", "invoice": sale.invoice_number},
    ))

    await db.commit()
    await db.refresh(sale)
    return SaleOut.model_validate(sale)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Refund
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@router.post("/sales/{sale_id}/refund", response_model=RefundOut, status_code=status.HTTP_201_CREATED)
async def request_refund(
    sale_id: UUID,
    body: RefundRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.CASHIER, UserRole.MANAGER, UserRole.SUPERADMIN)),
):
    """Request a refund. Manager approval required for completion."""
    result = await db.execute(
        select(Sale).options(selectinload(Sale.items)).where(Sale.id == sale_id)
    )
    sale = result.scalar_one_or_none()
    if not sale:
        raise HTTPException(status_code=404, detail="Sale not found")
    if sale.status != SaleStatus.COMPLETED:
        raise HTTPException(status_code=400, detail="Can only refund completed sales")

    items_map = {str(i.id): i for i in sale.items}
    refund_amount = Decimal("0")
    refund_items = []

    for ri in body.items:
        si = items_map.get(str(ri.sale_item_id))
        if not si:
            raise HTTPException(status_code=400, detail=f"Sale item {ri.sale_item_id} not found")
        if ri.quantity > si.quantity:
            raise HTTPException(status_code=400, detail=f"Refund qty exceeds sold qty for {si.product_name_snapshot}")

        refund_line = (ri.quantity / si.quantity) * si.line_total
        refund_amount += refund_line.quantize(Decimal("0.01"))
        refund_items.append({
            "sale_item_id": str(ri.sale_item_id),
            "product_id": str(si.product_id),
            "quantity": str(ri.quantity),
            "reason": ri.reason,
        })

    refund = Refund(
        original_sale_id=sale.id,
        cashier_id=current_user.id,
        items=refund_items,
        refund_amount=refund_amount,
        payment_method=PaymentMethod(body.payment_method) if body.payment_method != "ORIGINAL_METHOD" else sale.payment_method,
        reason=body.reason,
        status=RefundStatus.PENDING,
    )
    db.add(refund)
    await db.commit()
    await db.refresh(refund)
    return RefundOut.model_validate(refund)


@router.patch("/refunds/{refund_id}/approve", response_model=RefundOut)
async def approve_refund(
    refund_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.MANAGER, UserRole.SUPERADMIN)),
):
    """Approve and complete a refund — restore inventory."""
    result = await db.execute(select(Refund).where(Refund.id == refund_id))
    refund = result.scalar_one_or_none()
    if not refund:
        raise HTTPException(status_code=404, detail="Refund not found")
    if refund.status != RefundStatus.PENDING:
        raise HTTPException(status_code=400, detail="Refund already processed")

    # Restore inventory
    sale_result = await db.execute(select(Sale).where(Sale.id == refund.original_sale_id))
    sale = sale_result.scalar_one()

    for ri in refund.items:
        product_id = UUID(ri["product_id"])
        qty = Decimal(ri["quantity"])

        inv_result = await db.execute(
            select(Inventory).where(
                Inventory.product_id == product_id,
                Inventory.branch_id == sale.branch_id,
            )
        )
        inv = inv_result.scalar_one_or_none()
        if inv:
            qty_before = inv.quantity
            inv.quantity += qty
            db.add(StockMovement(
                product_id=product_id, branch_id=sale.branch_id,
                movement_type=MovementType.RETURN,
                quantity_change=qty,
                quantity_before=qty_before, quantity_after=inv.quantity,
                reference_id=str(refund.id), reference_type="refund",
                user_id=current_user.id,
            ))

    refund.status = RefundStatus.COMPLETED
    refund.approved_by = current_user.id

    await db.commit()
    await db.refresh(refund)
    return RefundOut.model_validate(refund)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Customers
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@router.get("/customers", response_model=list[CustomerOut])
async def list_customers(
    search: str = Query("", max_length=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = select(Customer)
    if search:
        query = query.where(
            Customer.name.ilike(f"%{search}%") |
            Customer.phone.ilike(f"%{search}%")
        )
    result = await db.execute(query.order_by(Customer.name).limit(50))
    return [CustomerOut.model_validate(c) for c in result.scalars().all()]


@router.post("/customers", response_model=CustomerOut, status_code=status.HTTP_201_CREATED)
async def create_customer(
    body: CustomerCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    existing = await db.execute(select(Customer).where(Customer.phone == body.phone))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Customer with this phone already exists")
    customer = Customer(**body.model_dump())
    db.add(customer)
    await db.commit()
    await db.refresh(customer)
    return CustomerOut.model_validate(customer)


@router.patch("/customers/{customer_id}", response_model=CustomerOut)
async def update_customer(
    customer_id: UUID,
    body: CustomerUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(Customer).where(Customer.id == customer_id))
    customer = result.scalar_one_or_none()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(customer, k, v)
    await db.commit()
    await db.refresh(customer)
    return CustomerOut.model_validate(customer)
