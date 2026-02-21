"""Purchase Order API routes — full lifecycle."""
import math
from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_roles
from app.models.auth import User, UserRole
from app.models.inventory import (
    PurchaseOrder, PurchaseOrderItem, POStatus,
    Inventory, StockMovement, MovementType, Product,
)
from app.schemas.inventory import POCreate, POOut, PaginatedPOs, ReceiveGoods

router = APIRouter()


async def _generate_po_number(db: AsyncSession) -> str:
    now = datetime.now(timezone.utc).strftime("%Y%m%d")
    result = await db.execute(
        select(func.count()).select_from(PurchaseOrder)
        .where(PurchaseOrder.po_number.like(f"PO-{now}-%"))
    )
    seq = (result.scalar() or 0) + 1
    return f"PO-{now}-{seq:04d}"


@router.get("/", response_model=PaginatedPOs)
async def list_purchase_orders(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    status_filter: str | None = None,
    supplier_id: UUID | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = select(PurchaseOrder).options(selectinload(PurchaseOrder.items))
    if current_user.branch_id and current_user.role != UserRole.SUPERADMIN:
        query = query.where(PurchaseOrder.branch_id == current_user.branch_id)
    if status_filter:
        query = query.where(PurchaseOrder.status == POStatus(status_filter))
    if supplier_id:
        query = query.where(PurchaseOrder.supplier_id == supplier_id)

    count_q = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_q)).scalar() or 0

    query = query.order_by(PurchaseOrder.created_at.desc()).offset((page - 1) * limit).limit(limit)
    result = await db.execute(query)
    pos = result.scalars().unique().all()

    return PaginatedPOs(
        items=[POOut.model_validate(po) for po in pos],
        total=total, page=page, limit=limit,
        pages=math.ceil(total / limit) if total > 0 else 1,
    )


@router.post("/", response_model=POOut, status_code=status.HTTP_201_CREATED)
async def create_purchase_order(
    body: POCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPERADMIN, UserRole.MANAGER)),
):
    if not current_user.branch_id:
        raise HTTPException(status_code=400, detail="User must be assigned to a branch")

    po_number = await _generate_po_number(db)
    total = sum(item.quantity_ordered * item.cost_price_at_time for item in body.items)

    po = PurchaseOrder(
        po_number=po_number,
        supplier_id=body.supplier_id,
        branch_id=current_user.branch_id,
        status=POStatus.DRAFT,
        notes=body.notes,
        total_amount=total,
        created_by=current_user.id,
        expected_at=body.expected_at,
    )
    db.add(po)
    await db.flush()

    for item in body.items:
        poi = PurchaseOrderItem(
            purchase_order_id=po.id,
            product_id=item.product_id,
            quantity_ordered=item.quantity_ordered,
            cost_price_at_time=item.cost_price_at_time,
        )
        db.add(poi)

    await db.commit()

    # Reload with items
    result = await db.execute(
        select(PurchaseOrder).options(selectinload(PurchaseOrder.items)).where(PurchaseOrder.id == po.id)
    )
    po = result.scalar_one()
    return POOut.model_validate(po)


@router.patch("/{po_id}/send", response_model=POOut)
async def send_purchase_order(
    po_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPERADMIN, UserRole.MANAGER)),
):
    result = await db.execute(
        select(PurchaseOrder).options(selectinload(PurchaseOrder.items)).where(PurchaseOrder.id == po_id)
    )
    po = result.scalar_one_or_none()
    if not po:
        raise HTTPException(status_code=404, detail="PO not found")
    if po.status != POStatus.DRAFT:
        raise HTTPException(status_code=400, detail="Only DRAFT POs can be sent")
    po.status = POStatus.SENT
    await db.commit()
    await db.refresh(po)
    return POOut.model_validate(po)


@router.patch("/{po_id}/receive", response_model=POOut)
async def receive_goods(
    po_id: UUID,
    body: ReceiveGoods,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPERADMIN, UserRole.MANAGER, UserRole.STOCK_CLERK)),
):
    """Receive goods against a PO — updates inventory and creates stock movements."""
    result = await db.execute(
        select(PurchaseOrder).options(selectinload(PurchaseOrder.items)).where(PurchaseOrder.id == po_id)
    )
    po = result.scalar_one_or_none()
    if not po:
        raise HTTPException(status_code=404, detail="PO not found")
    if po.status not in (POStatus.SENT, POStatus.PARTIAL):
        raise HTTPException(status_code=400, detail="PO must be in SENT or PARTIAL status")

    items_map = {str(i.id): i for i in po.items}

    for recv in body.items:
        poi = items_map.get(str(recv.item_id))
        if not poi:
            raise HTTPException(status_code=400, detail=f"PO item {recv.item_id} not found")

        poi.quantity_received += recv.quantity_received

        # Update inventory
        inv_result = await db.execute(
            select(Inventory).where(
                Inventory.product_id == poi.product_id,
                Inventory.branch_id == po.branch_id,
            )
        )
        inv = inv_result.scalar_one_or_none()
        if not inv:
            inv = Inventory(
                product_id=poi.product_id,
                branch_id=po.branch_id,
                quantity=Decimal("0"),
            )
            db.add(inv)
            await db.flush()

        qty_before = inv.quantity
        inv.quantity += recv.quantity_received

        movement = StockMovement(
            product_id=poi.product_id,
            branch_id=po.branch_id,
            movement_type=MovementType.PURCHASE,
            quantity_change=recv.quantity_received,
            quantity_before=qty_before,
            quantity_after=inv.quantity,
            reference_id=str(po.id),
            reference_type="purchase_order",
            notes=f"PO #{po.po_number}",
            user_id=current_user.id,
        )
        db.add(movement)

    # Check if fully or partially received
    all_received = all(i.quantity_received >= i.quantity_ordered for i in po.items)
    po.status = POStatus.RECEIVED if all_received else POStatus.PARTIAL
    if all_received:
        po.received_at = datetime.now(timezone.utc)

    await db.commit()

    result = await db.execute(
        select(PurchaseOrder).options(selectinload(PurchaseOrder.items)).where(PurchaseOrder.id == po.id)
    )
    po = result.scalar_one()
    return POOut.model_validate(po)
