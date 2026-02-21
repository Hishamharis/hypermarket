"""Seed database with initial data for development/testing."""
import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select, text

from app.core.database import async_session_factory
from app.core.security import hash_password
from app.models.auth import User, UserRole, Branch
from app.models.inventory import Category, Supplier, Product, Inventory, ProductUnit
from app.models.sales import Customer, Discount, DiscountType, CustomerTier
from app.services.sku_service import generate_sku, generate_barcode_string


async def seed():
    """Seed the database with sample data."""
    async with async_session_factory() as db:
        # Check if already seeded
        result = await db.execute(select(Branch).limit(1))
        if result.scalar_one_or_none():
            print("Database already seeded. Skipping.")
            return

        print("🌱 Seeding database...")

        # ── Branches ─────────────────────────────────────────────
        main_branch = Branch(name="Main Store - Downtown", address="123 Market St", phone="+1-555-0100", currency_code="USD")
        west_branch = Branch(name="West Side Branch", address="456 West Ave", phone="+1-555-0200", currency_code="USD")
        db.add_all([main_branch, west_branch])
        await db.flush()
        print("  ✅ Branches created")

        # ── Users ────────────────────────────────────────────────
        users = [
            User(username="admin", email="admin@hypermarket.com", hashed_password=hash_password("Admin@2024!"),
                 full_name="System Administrator", role=UserRole.SUPERADMIN, branch_id=main_branch.id),
            User(username="manager1", email="manager@hypermarket.com", hashed_password=hash_password("Manager@2024!"),
                 full_name="John Manager", role=UserRole.MANAGER, branch_id=main_branch.id),
            User(username="cashier1", email="cashier1@hypermarket.com", hashed_password=hash_password("Cashier@2024!"),
                 full_name="Jane Cashier", role=UserRole.CASHIER, branch_id=main_branch.id),
            User(username="cashier2", email="cashier2@hypermarket.com", hashed_password=hash_password("Cashier@2024!"),
                 full_name="Bob Cashier", role=UserRole.CASHIER, branch_id=main_branch.id),
            User(username="clerk1", email="clerk@hypermarket.com", hashed_password=hash_password("Clerk@2024!"),
                 full_name="Alice Clerk", role=UserRole.STOCK_CLERK, branch_id=main_branch.id),
            User(username="manager2", email="manager2@hypermarket.com", hashed_password=hash_password("Manager@2024!"),
                 full_name="Sarah Manager", role=UserRole.MANAGER, branch_id=west_branch.id),
        ]
        db.add_all(users)
        await db.flush()
        print("  ✅ Users created (admin/Admin@2024!)")

        # ── Categories ───────────────────────────────────────────
        categories = [
            Category(name="Fruits & Vegetables", slug="fruits-vegetables"),
            Category(name="Dairy & Eggs", slug="dairy-eggs"),
            Category(name="Beverages", slug="beverages"),
            Category(name="Snacks & Chips", slug="snacks-chips"),
            Category(name="Bakery", slug="bakery"),
            Category(name="Meat & Seafood", slug="meat-seafood"),
            Category(name="Household", slug="household"),
            Category(name="Personal Care", slug="personal-care"),
        ]
        db.add_all(categories)
        await db.flush()
        print("  ✅ Categories created")

        # ── Suppliers ────────────────────────────────────────────
        suppliers = [
            Supplier(name="Fresh Farms Inc.", contact_person="Tom Green", phone="+1-555-1001",
                     email="orders@freshfarms.com", payment_terms="Net 30", lead_time_days=3),
            Supplier(name="Dairy Direct", contact_person="Lisa White", phone="+1-555-1002",
                     email="supply@dairydirect.com", payment_terms="Net 15", lead_time_days=2),
            Supplier(name="BevCo Distributors", contact_person="Mark Brown", phone="+1-555-1003",
                     email="sales@bevco.com", payment_terms="Net 45", lead_time_days=5),
            Supplier(name="General Goods Ltd.", contact_person="Sarah Lee", phone="+1-555-1004",
                     email="orders@generalgoods.com", payment_terms="Net 30", lead_time_days=7),
        ]
        db.add_all(suppliers)
        await db.flush()
        print("  ✅ Suppliers created")

        # ── Products ─────────────────────────────────────────────
        products_data = [
            ("Organic Apples (1kg)", categories[0], suppliers[0], Decimal("2.50"), Decimal("4.99"), "KG", 150),
            ("Bananas (1kg)", categories[0], suppliers[0], Decimal("1.20"), Decimal("2.49"), "KG", 200),
            ("Carrots (500g)", categories[0], suppliers[0], Decimal("0.80"), Decimal("1.99"), "PCS", 100),
            ("Fresh Milk (1L)", categories[1], suppliers[1], Decimal("1.50"), Decimal("3.29"), "PCS", 250),
            ("Greek Yogurt", categories[1], suppliers[1], Decimal("2.00"), Decimal("4.49"), "PCS", 120),
            ("Large Eggs (12pk)", categories[1], suppliers[1], Decimal("2.80"), Decimal("5.99"), "PACK", 80),
            ("Coca-Cola (2L)", categories[2], suppliers[2], Decimal("1.00"), Decimal("2.49"), "PCS", 300),
            ("Orange Juice (1L)", categories[2], suppliers[2], Decimal("1.50"), Decimal("3.99"), "PCS", 150),
            ("Sparkling Water (1L)", categories[2], suppliers[2], Decimal("0.60"), Decimal("1.49"), "PCS", 200),
            ("Potato Chips (200g)", categories[3], suppliers[3], Decimal("1.20"), Decimal("3.49"), "PCS", 180),
            ("Mixed Nuts (400g)", categories[3], suppliers[3], Decimal("3.50"), Decimal("7.99"), "PCS", 90),
            ("Sourdough Bread", categories[4], suppliers[3], Decimal("2.00"), Decimal("4.99"), "PCS", 60),
            ("Croissants (4pk)", categories[4], suppliers[3], Decimal("2.50"), Decimal("5.49"), "PACK", 40),
            ("Chicken Breast (1kg)", categories[5], suppliers[0], Decimal("5.00"), Decimal("9.99"), "KG", 70),
            ("Salmon Fillet (500g)", categories[5], suppliers[0], Decimal("8.00"), Decimal("14.99"), "PCS", 30),
            ("Dish Soap (500ml)", categories[6], suppliers[3], Decimal("1.80"), Decimal("3.99"), "PCS", 100),
            ("Paper Towels (6pk)", categories[6], suppliers[3], Decimal("3.00"), Decimal("6.99"), "PACK", 75),
            ("Shampoo (400ml)", categories[7], suppliers[3], Decimal("3.50"), Decimal("7.99"), "PCS", 60),
            ("Toothpaste (100g)", categories[7], suppliers[3], Decimal("1.50"), Decimal("3.49"), "PCS", 120),
            ("Coffee Beans (500g)", categories[2], suppliers[2], Decimal("6.00"), Decimal("12.99"), "PCS", 85),
        ]

        for name, cat, sup, cost, price, unit, stock in products_data:
            sku = await generate_sku(db, cat.id)
            barcode = generate_barcode_string(f"{name}-{sku}")
            product = Product(
                name=name, sku=sku, barcode=barcode,
                category_id=cat.id, supplier_id=sup.id,
                cost_price=cost, selling_price=price,
                unit=ProductUnit(unit), tax_rate=Decimal("8.5"),
            )
            db.add(product)
            await db.flush()

            # Create inventory for main branch
            inv = Inventory(
                product_id=product.id, branch_id=main_branch.id,
                quantity=Decimal(stock), reorder_level=Decimal("20"), reorder_quantity=Decimal("100"),
            )
            db.add(inv)
            # West branch with 60% of main stock
            inv_w = Inventory(
                product_id=product.id, branch_id=west_branch.id,
                quantity=Decimal(int(stock * 0.6)), reorder_level=Decimal("15"), reorder_quantity=Decimal("75"),
            )
            db.add(inv_w)

        print("  ✅ 20 products with inventory created")

        # ── Customers ────────────────────────────────────────────
        customers = [
            Customer(name="Emily Wilson", phone="+1-555-2001", email="emily@email.com",
                     loyalty_points=500, total_lifetime_spend=Decimal("1250.00"), tier=CustomerTier.SILVER),
            Customer(name="David Chen", phone="+1-555-2002", email="david@email.com",
                     loyalty_points=1200, total_lifetime_spend=Decimal("3400.00"), tier=CustomerTier.GOLD),
            Customer(name="Maria Garcia", phone="+1-555-2003",
                     loyalty_points=150, total_lifetime_spend=Decimal("450.00")),
        ]
        db.add_all(customers)
        print("  ✅ Customers created")

        # ── Discounts ────────────────────────────────────────────
        now = datetime.now(timezone.utc)
        discounts = [
            Discount(code="WELCOME10", name="Welcome 10% Off", type=DiscountType.PERCENTAGE,
                     value=Decimal("10"), valid_from=now, valid_until=now + timedelta(days=90)),
            Discount(code="SAVE5", name="$5 Off $50+", type=DiscountType.FIXED_AMOUNT,
                     value=Decimal("5"), minimum_cart_value=Decimal("50"),
                     valid_from=now, valid_until=now + timedelta(days=60)),
            Discount(code="FRESH20", name="20% Fresh Produce", type=DiscountType.CATEGORY_WIDE,
                     value=Decimal("20"), applicable_category_id=categories[0].id,
                     valid_from=now, valid_until=now + timedelta(days=30)),
        ]
        db.add_all(discounts)
        print("  ✅ Discounts created")

        await db.commit()
        print("\n🎉 Database seeded successfully!")
        print("   Login: admin / Admin@2024!")
        print("   Manager: manager1 / Manager@2024!")
        print("   Cashier: cashier1 / Cashier@2024!")


if __name__ == "__main__":
    asyncio.run(seed())
