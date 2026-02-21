"""Branch API routes — SUPERADMIN only."""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import require_roles
from app.models.auth import UserRole, User, Branch
from app.schemas.auth import BranchCreate, BranchOut

router = APIRouter()


@router.get("/", response_model=list[BranchOut])
async def list_branches(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPERADMIN, UserRole.MANAGER)),
):
    result = await db.execute(select(Branch).order_by(Branch.name))
    return [BranchOut.model_validate(b) for b in result.scalars().all()]


@router.post("/", response_model=BranchOut, status_code=status.HTTP_201_CREATED)
async def create_branch(
    body: BranchCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPERADMIN)),
):
    branch = Branch(**body.model_dump())
    db.add(branch)
    await db.commit()
    await db.refresh(branch)
    return BranchOut.model_validate(branch)


@router.patch("/{branch_id}", response_model=BranchOut)
async def update_branch(
    branch_id: UUID,
    body: BranchCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPERADMIN)),
):
    result = await db.execute(select(Branch).where(Branch.id == branch_id))
    branch = result.scalar_one_or_none()
    if not branch:
        raise HTTPException(status_code=404, detail="Branch not found")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(branch, k, v)
    await db.commit()
    await db.refresh(branch)
    return BranchOut.model_validate(branch)
