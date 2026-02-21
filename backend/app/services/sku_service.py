"""SKU and Barcode auto-generation service."""
import os
from io import BytesIO

import barcode
from barcode.writer import ImageWriter
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.inventory import Product, Category


async def generate_sku(db: AsyncSession, category_id) -> str:
    """Generate SKU in format HYP-{CAT}-{6digits}."""
    # Get category code (first 3 letters uppercase)
    result = await db.execute(select(Category).where(Category.id == category_id))
    category = result.scalar_one_or_none()
    if not category:
        cat_code = "GEN"
    else:
        cat_code = category.name[:3].upper().replace(" ", "X")

    # Count existing products in this category
    count_result = await db.execute(
        select(func.count()).select_from(Product).where(Product.category_id == category_id)
    )
    count = (count_result.scalar() or 0) + 1

    return f"HYP-{cat_code}-{count:06d}"


def generate_barcode_string(product_id: str) -> str:
    """Generate a unique barcode string from product ID hash."""
    import hashlib
    hash_val = hashlib.md5(product_id.encode()).hexdigest()
    # Take first 12 digits (numeric) for Code128
    numeric = "".join([str(int(c, 16) % 10) for c in hash_val[:12]])
    return numeric


def generate_barcode_image(barcode_string: str, product_id: str) -> str:
    """Generate barcode PNG image, save to static/barcodes/, return filename."""
    os.makedirs("static/barcodes", exist_ok=True)

    code128 = barcode.get("code128", barcode_string, writer=ImageWriter())
    filepath = f"static/barcodes/{product_id}"
    saved_path = code128.save(filepath, options={
        "module_width": 0.4,
        "module_height": 12,
        "font_size": 10,
        "text_distance": 3,
        "quiet_zone": 5,
    })
    return saved_path
