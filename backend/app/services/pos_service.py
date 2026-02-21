"""POS Checkout Service — atomic transaction with inventory locking."""
import math
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID

import structlog
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.inventory import Product, Inventory, StockMovement, MovementType
from app.models.sales import (
    Sale, SaleItem, Customer, Discount, POSSession, SaleStatus,
    PaymentMethod, DiscountType,
)
from app.models.auth import AuditLog, AuditAction, User
from app.schemas.sales import CheckoutRequest, SaleOut

logger = structlog.get_logger()

# Default config values (will be replaced by SystemConfig in Phase 5)
POINTS_PER_DOLLAR = 1
POINTS_REDEMPTION_RATE = 100  # 100 points = $1


class CheckoutService:
    """Handles the complete POS checkout flow in a single DB transaction."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def process_checkout(
        self,
        request: CheckoutRequest,
        cashier: User,
        session: POSSession,
    ) -> Sale:
        """Process a complete checkout atomically with SELECT FOR UPDATE locking."""

        # ── 1. Generate invoice number ───────────────────────────────
        invoice_number = await self._generate_invoice_number(session.branch_id)

        # ── 2. Lock and validate inventory rows ──────────────────────
        line_items_data = []
        for item in request.items:
            # Lock product and inventory rows
            prod_result = await self.db.execute(
                select(Product).where(Product.id == item.product_id).with_for_update()
            )
            product = prod_result.scalar_one_or_none()
            if not product or not product.is_active:
                raise ValueError(f"Product {item.product_id} not found or inactive")

            inv_result = await self.db.execute(
                select(Inventory).where(
                    Inventory.product_id == item.product_id,
                    Inventory.branch_id == session.branch_id,
                ).with_for_update()
            )
            inv = inv_result.scalar_one_or_none()
            if not inv or inv.quantity < item.quantity:
                available = inv.quantity if inv else 0
                raise ValueError(
                    f"Insufficient stock for {product.name}: need {item.quantity}, have {available}"
                )

            line_items_data.append({
                "product": product,
                "inventory": inv,
                "quantity": item.quantity,
            })

        # ── 3. Apply discount if provided ────────────────────────────
        discount_amount = Decimal("0")
        discount_obj = None
        if request.discount_code:
            discount_obj = await self._validate_discount(request.discount_code)

        # ── 4. Calculate line items ──────────────────────────────────
        sale_items = []
        subtotal = Decimal("0")
        total_tax = Decimal("0")

        for data in line_items_data:
            product = data["product"]
            qty = data["quantity"]

            line_subtotal = (qty * product.selling_price).quantize(Decimal("0.01"), ROUND_HALF_UP)
            line_tax = (line_subtotal * product.tax_rate / 100).quantize(Decimal("0.01"), ROUND_HALF_UP)

            # Apply category-wide discount
            item_discount_pct = Decimal("0")
            if discount_obj and discount_obj.type == DiscountType.CATEGORY_WIDE:
                if product.category_id == discount_obj.applicable_category_id:
                    item_discount_pct = discount_obj.value

            line_discount = (line_subtotal * item_discount_pct / 100).quantize(Decimal("0.01"), ROUND_HALF_UP)
            line_total = line_subtotal + line_tax - line_discount

            sale_items.append(SaleItem(
                product_id=product.id,
                product_name_snapshot=product.name,
                sku_snapshot=product.sku,
                quantity=qty,
                unit_price_snapshot=product.selling_price,
                cost_price_snapshot=product.cost_price,
                discount_percent=item_discount_pct,
                tax_rate_snapshot=product.tax_rate,
                line_subtotal=line_subtotal,
                line_tax=line_tax,
                line_total=line_total,
            ))

            subtotal += line_subtotal
            total_tax += line_tax

        # ── 5. Calculate totals ──────────────────────────────────────
        if discount_obj:
            if discount_obj.type == DiscountType.PERCENTAGE:
                discount_amount = (subtotal * discount_obj.value / 100).quantize(Decimal("0.01"), ROUND_HALF_UP)
            elif discount_obj.type == DiscountType.FIXED_AMOUNT:
                discount_amount = min(discount_obj.value, subtotal)
            elif discount_obj.type == DiscountType.CATEGORY_WIDE:
                # Already applied per-item above
                discount_amount = sum(
                    si.line_subtotal * si.discount_percent / 100 for si in sale_items
                ).quantize(Decimal("0.01"), ROUND_HALF_UP)

            # Check min cart value
            if subtotal < discount_obj.minimum_cart_value:
                discount_amount = Decimal("0")
                discount_obj = None

        total_amount = subtotal + total_tax - discount_amount

        # ── 6. Loyalty points redemption ─────────────────────────────
        loyalty_points_redeemed = 0
        customer = None
        if request.customer_id:
            cust_result = await self.db.execute(
                select(Customer).where(Customer.id == request.customer_id).with_for_update()
            )
            customer = cust_result.scalar_one_or_none()

            if customer and request.loyalty_points_to_redeem > 0:
                if customer.loyalty_points < request.loyalty_points_to_redeem:
                    raise ValueError("Insufficient loyalty points")
                loyalty_points_redeemed = request.loyalty_points_to_redeem
                redemption_value = Decimal(loyalty_points_redeemed) / POINTS_REDEMPTION_RATE
                total_amount = max(Decimal("0"), total_amount - redemption_value)
                customer.loyalty_points -= loyalty_points_redeemed

        # ── 7. Calculate change due ──────────────────────────────────
        change_due = Decimal("0")
        if request.payment_method == "CASH":
            if request.amount_tendered < total_amount:
                raise ValueError("Insufficient amount tendered")
            change_due = request.amount_tendered - total_amount

        # ── 8. Create Sale record ────────────────────────────────────
        sale = Sale(
            invoice_number=invoice_number,
            session_id=session.id,
            branch_id=session.branch_id,
            cashier_id=cashier.id,
            customer_id=request.customer_id,
            payment_method=PaymentMethod(request.payment_method),
            split_details=request.split_details.model_dump() if request.split_details else None,
            subtotal=subtotal,
            discount_amount=discount_amount,
            tax_amount=total_tax,
            total_amount=total_amount,
            amount_tendered=request.amount_tendered,
            change_due=change_due,
            loyalty_points_redeemed=loyalty_points_redeemed,
            status=SaleStatus.COMPLETED,
        )
        self.db.add(sale)
        await self.db.flush()

        # ── 9. Add sale items ────────────────────────────────────────
        for si in sale_items:
            si.sale_id = sale.id
            self.db.add(si)

        # ── 10. Deduct inventory and create stock movements ──────────
        for data in line_items_data:
            inv = data["inventory"]
            qty = data["quantity"]
            product = data["product"]

            qty_before = inv.quantity
            inv.quantity -= qty

            movement = StockMovement(
                product_id=product.id,
                branch_id=session.branch_id,
                movement_type=MovementType.SALE,
                quantity_change=-qty,
                quantity_before=qty_before,
                quantity_after=inv.quantity,
                reference_id=str(sale.id),
                reference_type="sale",
                notes=f"Sale #{invoice_number}",
                user_id=cashier.id,
            )
            self.db.add(movement)

        # ── 11. Update discount usage ────────────────────────────────
        if discount_obj and discount_amount > 0:
            discount_obj.times_used += 1

        # ── 12. Calculate loyalty points earned ──────────────────────
        points_earned = int(total_amount * POINTS_PER_DOLLAR)
        sale.loyalty_points_earned = points_earned

        if customer:
            customer.loyalty_points += points_earned
            customer.total_lifetime_spend += total_amount

        # ── 13. Audit log ────────────────────────────────────────────
        audit = AuditLog(
            user_id=cashier.id,
            action=AuditAction.SALE,
            target_table="sales",
            target_id=str(sale.id),
            after_state={
                "invoice_number": invoice_number,
                "total": str(total_amount),
                "items_count": len(sale_items),
            },
        )
        self.db.add(audit)

        # ── 14. Commit ───────────────────────────────────────────────
        await self.db.commit()
        await self.db.refresh(sale)

        logger.info(
            "Checkout completed",
            invoice=invoice_number,
            total=str(total_amount),
            cashier=str(cashier.id),
        )

        return sale

    async def _generate_invoice_number(self, branch_id: UUID) -> str:
        """Generate unique invoice: INV-{BRANCH_PREFIX}-{YYYYMMDD}-{seq}."""
        now = datetime.now(timezone.utc)
        date_str = now.strftime("%Y%m%d")
        prefix = str(branch_id)[:4].upper()

        result = await self.db.execute(
            select(func.count()).select_from(Sale)
            .where(Sale.invoice_number.like(f"INV-{prefix}-{date_str}-%"))
        )
        seq = (result.scalar() or 0) + 1
        return f"INV-{prefix}-{date_str}-{seq:04d}"

    async def _validate_discount(self, code: str) -> Discount:
        """Validate discount code and return Discount object."""
        result = await self.db.execute(
            select(Discount).where(Discount.code == code).with_for_update()
        )
        discount = result.scalar_one_or_none()
        if not discount:
            raise ValueError(f"Discount code '{code}' not found")
        if not discount.is_active:
            raise ValueError("Discount code is inactive")

        now = datetime.now(timezone.utc)
        if discount.valid_from.replace(tzinfo=timezone.utc) > now:
            raise ValueError("Discount is not yet valid")
        if discount.valid_until.replace(tzinfo=timezone.utc) < now:
            raise ValueError("Discount has expired")
        if discount.max_uses and discount.times_used >= discount.max_uses:
            raise ValueError("Discount usage limit reached")

        return discount
