"""Discount management API routes."""
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from decimal import Decimal
from typing import Optional

from app.core.database import get_db
from app.core.dependencies import require_roles, get_current_user
from app.models.auth import UserRole, User
from app.models.sales import Discount, DiscountType

router = APIRouter()


class DiscountCreate(BaseModel):
    model_config = ConfigDict(strict=True)
    code: str = Field(..., min_length=1, max_length=50)
    name: str = Field(..., min_length=1, max_length=200)
    type: str = Field(..., pattern="^(PERCENTAGE|FIXED_AMOUNT|BOGO|CATEGORY_WIDE)$")
    value: Decimal = Field(..., ge=0)
    minimum_cart_value: Decimal = Field(default=Decimal("0"), ge=0)
    applicable_category_id: Optional[UUID] = None
    max_uses: Optional[int] = None
    valid_from: datetime
    valid_until: datetime
    is_active: bool = True


class DiscountOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    code: str
    name: str
    type: str
    value: Decimal
    minimum_cart_value: Decimal
    applicable_category_id: Optional[UUID]
    max_uses: Optional[int]
    times_used: int
    valid_from: datetime
    valid_until: datetime
    is_active: bool


@router.get("/", response_model=list[DiscountOut])
async def list_discounts(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(Discount).order_by(Discount.valid_from.desc()))
    return [DiscountOut.model_validate(d) for d in result.scalars().all()]


@router.post("/", response_model=DiscountOut, status_code=status.HTTP_201_CREATED)
async def create_discount(
    body: DiscountCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPERADMIN, UserRole.MANAGER)),
):
    existing = await db.execute(select(Discount).where(Discount.code == body.code))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Discount code already exists")
    d = Discount(
        code=body.code, name=body.name, type=DiscountType(body.type),
        value=body.value, minimum_cart_value=body.minimum_cart_value,
        applicable_category_id=body.applicable_category_id,
        max_uses=body.max_uses, valid_from=body.valid_from,
        valid_until=body.valid_until, is_active=body.is_active,
    )
    db.add(d)
    await db.commit()
    await db.refresh(d)
    return DiscountOut.model_validate(d)


@router.patch("/{discount_id}", response_model=DiscountOut)
async def update_discount(
    discount_id: UUID,
    body: DiscountCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPERADMIN, UserRole.MANAGER)),
):
    result = await db.execute(select(Discount).where(Discount.id == discount_id))
    discount = result.scalar_one_or_none()
    if not discount:
        raise HTTPException(status_code=404, detail="Discount not found")
    for k, v in body.model_dump(exclude_unset=True).items():
        if k == "type":
            v = DiscountType(v)
        setattr(discount, k, v)
    await db.commit()
    await db.refresh(discount)
    return DiscountOut.model_validate(discount)


@router.delete("/{discount_id}")
async def deactivate_discount(
    discount_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPERADMIN, UserRole.MANAGER)),
):
    result = await db.execute(select(Discount).where(Discount.id == discount_id))
    discount = result.scalar_one_or_none()
    if not discount:
        raise HTTPException(status_code=404, detail="Discount not found")
    discount.is_active = False
    await db.commit()
    return {"detail": "Discount deactivated"}
