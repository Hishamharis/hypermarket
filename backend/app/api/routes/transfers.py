"""Stock Transfer API routes — request, approve, complete."""
from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_roles
from app.models.auth import User, UserRole
from app.models.inventory import (
    StockTransfer, TransferStatus, Inventory, StockMovement, MovementType,
)
from app.schemas.inventory import TransferCreate, TransferOut

router = APIRouter()


@router.get("/", response_model=list[TransferOut])
async def list_transfers(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = select(StockTransfer)
    if current_user.branch_id and current_user.role != UserRole.SUPERADMIN:
        query = query.where(
            (StockTransfer.from_branch_id == current_user.branch_id) |
            (StockTransfer.to_branch_id == current_user.branch_id)
        )
    result = await db.execute(query.order_by(StockTransfer.created_at.desc()))
    return [TransferOut.model_validate(t) for t in result.scalars().all()]


@router.post("/", response_model=TransferOut, status_code=status.HTTP_201_CREATED)
async def create_transfer(
    body: TransferCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPERADMIN, UserRole.MANAGER, UserRole.STOCK_CLERK)),
):
    if body.from_branch_id == body.to_branch_id:
        raise HTTPException(status_code=400, detail="Cannot transfer to the same branch")

    transfer = StockTransfer(
        from_branch_id=body.from_branch_id,
        to_branch_id=body.to_branch_id,
        status=TransferStatus.PENDING,
        items=[{"product_id": str(i.product_id), "quantity": str(i.quantity)} for i in body.items],
        notes=body.notes,
        requested_by=current_user.id,
    )
    db.add(transfer)
    await db.commit()
    await db.refresh(transfer)
    return TransferOut.model_validate(transfer)


@router.patch("/{transfer_id}/approve", response_model=TransferOut)
async def approve_transfer(
    transfer_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPERADMIN, UserRole.MANAGER)),
):
    """Approve transfer and deduct from source branch inventory."""
    result = await db.execute(select(StockTransfer).where(StockTransfer.id == transfer_id))
    transfer = result.scalar_one_or_none()
    if not transfer:
        raise HTTPException(status_code=404, detail="Transfer not found")
    if transfer.status != TransferStatus.PENDING:
        raise HTTPException(status_code=400, detail="Only PENDING transfers can be approved")

    # Deduct from source branch
    for item_data in transfer.items:
        product_id = UUID(item_data["product_id"])
        qty = Decimal(item_data["quantity"])

        inv_result = await db.execute(
            select(Inventory).where(
                Inventory.product_id == product_id,
                Inventory.branch_id == transfer.from_branch_id,
            )
        )
        inv = inv_result.scalar_one_or_none()
        if not inv or inv.quantity < qty:
            raise HTTPException(status_code=400, detail=f"Insufficient stock for product {product_id}")

        qty_before = inv.quantity
        inv.quantity -= qty
        db.add(StockMovement(
            product_id=product_id, branch_id=transfer.from_branch_id,
            movement_type=MovementType.TRANSFER_OUT,
            quantity_change=-qty, quantity_before=qty_before, quantity_after=inv.quantity,
            reference_id=str(transfer.id), reference_type="stock_transfer",
            user_id=current_user.id,
        ))

    transfer.status = TransferStatus.IN_TRANSIT
    transfer.approved_by = current_user.id
    await db.commit()
    await db.refresh(transfer)
    return TransferOut.model_validate(transfer)


@router.patch("/{transfer_id}/complete", response_model=TransferOut)
async def complete_transfer(
    transfer_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPERADMIN, UserRole.MANAGER, UserRole.STOCK_CLERK)),
):
    """Complete transfer — add to destination branch inventory."""
    result = await db.execute(select(StockTransfer).where(StockTransfer.id == transfer_id))
    transfer = result.scalar_one_or_none()
    if not transfer:
        raise HTTPException(status_code=404, detail="Transfer not found")
    if transfer.status != TransferStatus.IN_TRANSIT:
        raise HTTPException(status_code=400, detail="Only IN_TRANSIT transfers can be completed")

    for item_data in transfer.items:
        product_id = UUID(item_data["product_id"])
        qty = Decimal(item_data["quantity"])

        inv_result = await db.execute(
            select(Inventory).where(
                Inventory.product_id == product_id,
                Inventory.branch_id == transfer.to_branch_id,
            )
        )
        inv = inv_result.scalar_one_or_none()
        if not inv:
            inv = Inventory(product_id=product_id, branch_id=transfer.to_branch_id, quantity=Decimal("0"))
            db.add(inv)
            await db.flush()

        qty_before = inv.quantity
        inv.quantity += qty
        db.add(StockMovement(
            product_id=product_id, branch_id=transfer.to_branch_id,
            movement_type=MovementType.TRANSFER_IN,
            quantity_change=qty, quantity_before=qty_before, quantity_after=inv.quantity,
            reference_id=str(transfer.id), reference_type="stock_transfer",
            user_id=current_user.id,
        ))

    transfer.status = TransferStatus.COMPLETED
    transfer.completed_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(transfer)
    return TransferOut.model_validate(transfer)
