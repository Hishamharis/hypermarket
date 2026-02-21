"""Product API routes — CRUD, barcode lookup, bulk import."""
import csv
import io
import math
from decimal import Decimal
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, Request, UploadFile, File, status
from fastapi.responses import FileResponse
from sqlalchemy import select, func, or_, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_roles
from app.models.auth import User, UserRole, AuditLog, AuditAction
from app.models.inventory import Product, Category, Supplier, Inventory, ProductUnit
from app.schemas.inventory import (
    ProductCreate, ProductUpdate, ProductOut, ProductWithStock,
    PaginatedProducts,
)
from app.services.sku_service import generate_sku, generate_barcode_string, generate_barcode_image

logger = structlog.get_logger()
router = APIRouter()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# GET /api/products/
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@router.get("/", response_model=PaginatedProducts)
async def list_products(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    search: str = Query("", max_length=200),
    category_id: UUID | None = None,
    supplier_id: UUID | None = None,
    low_stock: bool = False,
    branch_id: UUID | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List products with filtering, search, and pagination."""
    # Use user's branch if not specified
    effective_branch = branch_id or current_user.branch_id

    query = select(Product).where(Product.is_active == True)

    if search:
        query = query.where(
            or_(
                Product.name.ilike(f"%{search}%"),
                Product.sku.ilike(f"%{search}%"),
                Product.barcode.ilike(f"%{search}%"),
            )
        )
    if category_id:
        query = query.where(Product.category_id == category_id)
    if supplier_id:
        query = query.where(Product.supplier_id == supplier_id)

    # Count
    count_q = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_q)).scalar() or 0

    # Paginate
    query = query.order_by(Product.name).offset((page - 1) * limit).limit(limit)
    result = await db.execute(query)
    products = result.scalars().all()

    # Enrich with stock info
    items = []
    for p in products:
        inv_q = select(Inventory).where(Inventory.product_id == p.id)
        if effective_branch:
            inv_q = inv_q.where(Inventory.branch_id == effective_branch)
        inv_result = await db.execute(inv_q)
        inv = inv_result.scalar_one_or_none()

        cat_result = await db.execute(select(Category.name).where(Category.id == p.category_id))
        cat_name = cat_result.scalar_one_or_none()

        sup_name = None
        if p.supplier_id:
            sup_result = await db.execute(select(Supplier.name).where(Supplier.id == p.supplier_id))
            sup_name = sup_result.scalar_one_or_none()

        stock_qty = inv.quantity if inv else Decimal("0")
        reorder = inv.reorder_level if inv else Decimal("10")

        if low_stock and stock_qty > reorder:
            continue

        items.append(ProductWithStock(
            **ProductOut.model_validate(p).model_dump(),
            stock_quantity=stock_qty,
            reorder_level=reorder,
            category_name=cat_name,
            supplier_name=sup_name,
        ))

    if low_stock:
        total = len(items)

    return PaginatedProducts(
        items=items,
        total=total,
        page=page,
        limit=limit,
        pages=math.ceil(total / limit) if total > 0 else 1,
    )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# POST /api/products/
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@router.post("/", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
async def create_product(
    body: ProductCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPERADMIN, UserRole.MANAGER, UserRole.STOCK_CLERK)),
):
    """Create product with auto-generated SKU and barcode."""
    # Validate category
    cat = await db.execute(select(Category).where(Category.id == body.category_id))
    if not cat.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Category not found")

    # Generate SKU
    sku = await generate_sku(db, body.category_id)

    # Create product
    product = Product(
        name=body.name,
        sku=sku,
        barcode="placeholder",
        category_id=body.category_id,
        supplier_id=body.supplier_id,
        description=body.description,
        unit=ProductUnit(body.unit),
        cost_price=body.cost_price,
        selling_price=body.selling_price,
        tax_rate=body.tax_rate,
        image_url=body.image_url,
    )
    db.add(product)
    await db.flush()

    # Generate barcode
    barcode_str = generate_barcode_string(str(product.id))
    product.barcode = barcode_str
    try:
        generate_barcode_image(barcode_str, str(product.id))
    except Exception as e:
        logger.warning("Barcode image generation failed", error=str(e))

    # Create inventory record
    branch_id = current_user.branch_id
    if branch_id:
        inv = Inventory(
            product_id=product.id,
            branch_id=branch_id,
            quantity=body.initial_stock,
            reorder_level=body.reorder_level,
            reorder_quantity=body.reorder_quantity,
        )
        db.add(inv)

    # Audit log
    audit = AuditLog(
        user_id=current_user.id,
        action=AuditAction.CREATED,
        target_table="products",
        target_id=str(product.id),
        after_state={"name": product.name, "sku": sku},
        ip_address=request.client.host if request.client else None,
    )
    db.add(audit)

    await db.commit()
    await db.refresh(product)
    return ProductOut.model_validate(product)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# GET /api/products/{id}
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@router.get("/{product_id}", response_model=ProductOut)
async def get_product(
    product_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(Product).where(Product.id == product_id))
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return ProductOut.model_validate(product)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# PATCH /api/products/{id}
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@router.patch("/{product_id}", response_model=ProductOut)
async def update_product(
    product_id: UUID,
    body: ProductUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPERADMIN, UserRole.MANAGER, UserRole.STOCK_CLERK)),
):
    result = await db.execute(select(Product).where(Product.id == product_id))
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    before = {"name": product.name, "cost_price": str(product.cost_price), "selling_price": str(product.selling_price)}
    update_data = body.model_dump(exclude_unset=True)
    if "unit" in update_data:
        update_data["unit"] = ProductUnit(update_data["unit"])
    for k, v in update_data.items():
        setattr(product, k, v)
    after = {"name": product.name, "cost_price": str(product.cost_price), "selling_price": str(product.selling_price)}

    audit = AuditLog(
        user_id=current_user.id, action=AuditAction.EDITED,
        target_table="products", target_id=str(product.id),
        before_state=before, after_state=after,
        ip_address=request.client.host if request.client else None,
    )
    db.add(audit)
    await db.commit()
    await db.refresh(product)
    return ProductOut.model_validate(product)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# DELETE /api/products/{id} (soft delete)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@router.delete("/{product_id}")
async def delete_product(
    product_id: UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPERADMIN, UserRole.MANAGER)),
):
    result = await db.execute(select(Product).where(Product.id == product_id))
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    product.is_active = False
    audit = AuditLog(
        user_id=current_user.id, action=AuditAction.DELETED,
        target_table="products", target_id=str(product.id),
        before_state={"is_active": True}, after_state={"is_active": False},
        ip_address=request.client.host if request.client else None,
    )
    db.add(audit)
    await db.commit()
    return {"detail": "Product deactivated"}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# GET /api/products/barcode/{barcode}
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@router.get("/barcode/{barcode_value}", response_model=ProductOut)
async def lookup_by_barcode(
    barcode_value: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(Product).where(Product.barcode == barcode_value))
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return ProductOut.model_validate(product)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# GET /api/products/{id}/barcode.png
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@router.get("/{product_id}/barcode.png")
async def get_barcode_image(
    product_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    import os
    filepath = f"static/barcodes/{product_id}.png"
    if not os.path.exists(filepath):
        # Try to generate
        result = await db.execute(select(Product).where(Product.id == product_id))
        product = result.scalar_one_or_none()
        if not product:
            raise HTTPException(status_code=404, detail="Product not found")
        try:
            generate_barcode_image(product.barcode, str(product.id))
        except Exception:
            raise HTTPException(status_code=404, detail="Barcode image not available")

    return FileResponse(filepath, media_type="image/png")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# POST /api/products/bulk-import
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@router.post("/bulk-import")
async def bulk_import(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPERADMIN, UserRole.MANAGER)),
):
    """Import products from CSV. Expected columns: name, category_id, cost_price, selling_price, tax_rate, unit."""
    if not file.filename or not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only CSV files accepted")

    content = await file.read()
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large (max 5MB)")

    reader = csv.DictReader(io.StringIO(content.decode("utf-8")))
    created = 0
    errors = []

    for row_num, row in enumerate(reader, start=2):
        try:
            sku = await generate_sku(db, UUID(row["category_id"]))
            product = Product(
                name=row["name"],
                sku=sku,
                barcode="placeholder",
                category_id=UUID(row["category_id"]),
                cost_price=Decimal(row.get("cost_price", "0")),
                selling_price=Decimal(row.get("selling_price", "0")),
                tax_rate=Decimal(row.get("tax_rate", "0")),
                unit=ProductUnit(row.get("unit", "PCS")),
            )
            db.add(product)
            await db.flush()
            barcode_str = generate_barcode_string(str(product.id))
            product.barcode = barcode_str
            created += 1
        except Exception as e:
            errors.append({"row": row_num, "error": str(e)})

    if errors and created == 0:
        await db.rollback()
        raise HTTPException(status_code=400, detail={"message": "All rows failed", "errors": errors})

    await db.commit()
    return {"imported": created, "errors": errors}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# POST /api/products/print-labels
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
from pydantic import BaseModel

class PrintLabelsRequest(BaseModel):
    product_ids: list[UUID]
    skip_labels: int = 0
    copies_per_product: int = 1

@router.post("/print-labels")
async def print_labels(
    body: PrintLabelsRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPERADMIN, UserRole.MANAGER, UserRole.STOCK_CLERK)),
):
    """Generate Avery 5160 PDF with barcode labels for the specified products."""
    from app.services.barcode_label_service import BarcodeLabelService
    from fastapi.responses import StreamingResponse
    
    if not body.product_ids:
        raise HTTPException(status_code=400, detail="No products specified")
        
    result = await db.execute(select(Product).where(Product.id.in_(body.product_ids)))
    products = result.scalars().all()
    
    if not products:
        raise HTTPException(status_code=404, detail="Products not found")
        
    # Map for easy lookup and respect the requested order and copies
    product_map = {p.id: p for p in products}
    print_list = []
    
    for pid in body.product_ids:
        if pid in product_map:
            for _ in range(body.copies_per_product):
                print_list.append(product_map[pid])
                
    pdf_bytes = BarcodeLabelService.generate_avery_5160_pdf(print_list, skip_labels=body.skip_labels)
    
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=barcode_labels.pdf"}
    )
