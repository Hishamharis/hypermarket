"""Inventory management API routes — stock levels, adjustments, movements, valuation."""
import math
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_roles
from app.models.auth import User, UserRole
from app.models.inventory import (
    Inventory, Product, StockMovement, MovementType,
)
from app.schemas.inventory import (
    InventoryOut, StockAdjustment, StockMovementOut,
    PaginatedMovements, InventoryValuation,
)

router = APIRouter()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# GET /api/inventory/ — stock levels for branch
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@router.get("/", response_model=list[InventoryOut])
async def list_inventory(
    branch_id: UUID | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Stock levels auto-filtered to user's branch."""
    effective_branch = branch_id if current_user.role == UserRole.SUPERADMIN else current_user.branch_id
    query = select(Inventory)
    if effective_branch:
        query = query.where(Inventory.branch_id == effective_branch)
    result = await db.execute(query.order_by(Inventory.last_updated.desc()))
    return [InventoryOut.model_validate(i) for i in result.scalars().all()]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# POST /api/inventory/adjust — manual stock adjustment
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@router.post("/adjust", response_model=StockMovementOut)
async def adjust_stock(
    body: StockAdjustment,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPERADMIN, UserRole.MANAGER, UserRole.STOCK_CLERK)),
):
    """Manual stock adjustment with mandatory reason."""
    branch_id = current_user.branch_id
    if not branch_id:
        raise HTTPException(status_code=400, detail="User must be assigned to a branch")

    # Find inventory record
    result = await db.execute(
        select(Inventory).where(
            Inventory.product_id == body.product_id,
            Inventory.branch_id == branch_id,
        )
    )
    inv = result.scalar_one_or_none()
    if not inv:
        raise HTTPException(status_code=404, detail="Inventory record not found for this product/branch")

    quantity_before = inv.quantity
    inv.quantity += body.quantity_change
    quantity_after = inv.quantity

    if quantity_after < 0:
        raise HTTPException(status_code=400, detail="Adjustment would result in negative stock")

    movement = StockMovement(
        product_id=body.product_id,
        branch_id=branch_id,
        movement_type=MovementType.ADJUSTMENT,
        quantity_change=body.quantity_change,
        quantity_before=quantity_before,
        quantity_after=quantity_after,
        notes=body.reason,
        user_id=current_user.id,
    )
    db.add(movement)
    await db.commit()
    await db.refresh(movement)
    return StockMovementOut.model_validate(movement)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# GET /api/inventory/movements — paginated history
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@router.get("/movements", response_model=PaginatedMovements)
async def list_movements(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    product_id: UUID | None = None,
    movement_type: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = select(StockMovement)
    if current_user.branch_id and current_user.role != UserRole.SUPERADMIN:
        query = query.where(StockMovement.branch_id == current_user.branch_id)
    if product_id:
        query = query.where(StockMovement.product_id == product_id)
    if movement_type:
        query = query.where(StockMovement.movement_type == MovementType(movement_type))

    count_q = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_q)).scalar() or 0

    query = query.order_by(StockMovement.timestamp.desc()).offset((page - 1) * limit).limit(limit)
    result = await db.execute(query)

    return PaginatedMovements(
        items=[StockMovementOut.model_validate(m) for m in result.scalars().all()],
        total=total, page=page, limit=limit,
        pages=math.ceil(total / limit) if total > 0 else 1,
    )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# GET /api/inventory/valuation — stock value at cost + retail
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@router.get("/valuation", response_model=list[InventoryValuation])
async def inventory_valuation(
    branch_id: UUID | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPERADMIN, UserRole.MANAGER)),
):
    effective_branch = branch_id if current_user.role == UserRole.SUPERADMIN else current_user.branch_id

    query = select(Inventory, Product).join(Product, Inventory.product_id == Product.id)
    if effective_branch:
        query = query.where(Inventory.branch_id == effective_branch)
    query = query.where(Product.is_active == True)

    result = await db.execute(query)
    rows = result.all()

    valuations = []
    for inv, prod in rows:
        val_cost = inv.quantity * prod.cost_price
        val_retail = inv.quantity * prod.selling_price
        valuations.append(InventoryValuation(
            product_id=prod.id,
            product_name=prod.name,
            sku=prod.sku,
            quantity=inv.quantity,
            cost_price=prod.cost_price,
            selling_price=prod.selling_price,
            value_at_cost=val_cost,
            value_at_retail=val_retail,
            potential_profit=val_retail - val_cost,
        ))

    return valuations
