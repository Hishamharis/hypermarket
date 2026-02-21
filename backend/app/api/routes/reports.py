"""Reporting & Analytics API — dashboard KPIs, revenue charts, PDF/Excel exports."""
import io
import math
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Optional
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, Query, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select, func, and_, case, extract
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_roles
from app.models.auth import User, UserRole
from app.models.inventory import Inventory, Product, StockMovement, Category
from app.models.sales import Sale, SaleItem, SaleStatus, Customer, POSSession, SessionStatus

logger = structlog.get_logger()
router = APIRouter()


# ── Helpers ──────────────────────────────────────────────────────────
def _branch_filter(current_user: User, branch_id: UUID | None = None):
    if current_user.role == UserRole.SUPERADMIN and branch_id:
        return branch_id
    return current_user.branch_id


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# GET /api/reports/dashboard
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@router.get("/dashboard")
async def dashboard_kpis(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Dashboard KPIs: today's revenue, sales count, avg cart, top products, hourly trend."""
    branch_id = _branch_filter(current_user)
    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)

    base_q = select(Sale).where(
        Sale.status == SaleStatus.COMPLETED,
        Sale.created_at >= today_start,
    )
    if branch_id:
        base_q = base_q.where(Sale.branch_id == branch_id)

    # Today's revenue
    rev_q = select(func.sum(Sale.total_amount), func.count(Sale.id)).where(
        Sale.status == SaleStatus.COMPLETED, Sale.created_at >= today_start,
    )
    if branch_id:
        rev_q = rev_q.where(Sale.branch_id == branch_id)
    rev_result = await db.execute(rev_q)
    revenue_row = rev_result.one()
    today_revenue = float(revenue_row[0] or 0)
    today_sales_count = int(revenue_row[1] or 0)
    avg_cart_value = round(today_revenue / today_sales_count, 2) if today_sales_count else 0

    # Yesterday's revenue for comparison
    yesterday_start = today_start - timedelta(days=1)
    yesterday_q = select(func.sum(Sale.total_amount)).where(
        Sale.status == SaleStatus.COMPLETED,
        Sale.created_at >= yesterday_start,
        Sale.created_at < today_start,
    )
    if branch_id:
        yesterday_q = yesterday_q.where(Sale.branch_id == branch_id)
    yesterday_result = await db.execute(yesterday_q)
    yesterday_revenue = float(yesterday_result.scalar() or 0)
    revenue_change_pct = round(
        ((today_revenue - yesterday_revenue) / yesterday_revenue * 100) if yesterday_revenue > 0 else 0, 1
    )

    # Top 5 products today
    top_q = (
        select(SaleItem.product_name_snapshot, func.sum(SaleItem.quantity), func.sum(SaleItem.line_total))
        .join(Sale, SaleItem.sale_id == Sale.id)
        .where(Sale.status == SaleStatus.COMPLETED, Sale.created_at >= today_start)
    )
    if branch_id:
        top_q = top_q.where(Sale.branch_id == branch_id)
    top_q = top_q.group_by(SaleItem.product_name_snapshot).order_by(func.sum(SaleItem.line_total).desc()).limit(5)
    top_result = await db.execute(top_q)
    top_products = [
        {"product": r[0], "quantity_sold": float(r[1]), "revenue": float(r[2])}
        for r in top_result.all()
    ]

    # Hourly trend
    hourly_q = (
        select(extract("hour", Sale.created_at).label("hour"), func.sum(Sale.total_amount), func.count(Sale.id))
        .where(Sale.status == SaleStatus.COMPLETED, Sale.created_at >= today_start)
    )
    if branch_id:
        hourly_q = hourly_q.where(Sale.branch_id == branch_id)
    hourly_q = hourly_q.group_by("hour").order_by("hour")
    hourly_result = await db.execute(hourly_q)
    hourly_trend = [
        {"hour": int(r[0]), "revenue": float(r[1] or 0), "sales_count": int(r[2] or 0)}
        for r in hourly_result.all()
    ]

    # Low stock count
    low_stock_q = select(func.count()).select_from(Inventory).where(Inventory.quantity <= Inventory.reorder_level)
    if branch_id:
        low_stock_q = low_stock_q.where(Inventory.branch_id == branch_id)
    low_stock_count = (await db.execute(low_stock_q)).scalar() or 0

    # Customer count
    customer_count = (await db.execute(select(func.count()).select_from(Customer))).scalar() or 0

    # Active sessions
    active_sessions = (await db.execute(
        select(func.count()).select_from(POSSession).where(POSSession.status == SessionStatus.OPEN)
    )).scalar() or 0

    return {
        "today_revenue": today_revenue,
        "yesterday_revenue": yesterday_revenue,
        "revenue_change_pct": revenue_change_pct,
        "today_sales_count": today_sales_count,
        "avg_cart_value": avg_cart_value,
        "top_products": top_products,
        "hourly_trend": hourly_trend,
        "low_stock_count": low_stock_count,
        "customer_count": customer_count,
        "active_sessions": active_sessions,
    }


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# GET /api/reports/revenue — daily, weekly, monthly aggregation
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@router.get("/revenue")
async def revenue_report(
    period: str = Query("daily", regex="^(daily|weekly|monthly)$"),
    days: int = Query(30, ge=1, le=365),
    branch_id: UUID | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPERADMIN, UserRole.MANAGER)),
):
    """Revenue aggregated by period."""
    effective_branch = _branch_filter(current_user, branch_id)
    start_date = datetime.now(timezone.utc) - timedelta(days=days)

    if period == "daily":
        date_trunc = func.date_trunc("day", Sale.created_at)
    elif period == "weekly":
        date_trunc = func.date_trunc("week", Sale.created_at)
    else:
        date_trunc = func.date_trunc("month", Sale.created_at)

    query = (
        select(
            date_trunc.label("period"),
            func.sum(Sale.total_amount).label("revenue"),
            func.sum(Sale.tax_amount).label("tax"),
            func.sum(Sale.discount_amount).label("discounts"),
            func.count(Sale.id).label("sales_count"),
            func.sum(
                select(func.sum(SaleItem.cost_price_snapshot * SaleItem.quantity))
                .where(SaleItem.sale_id == Sale.id).correlate(Sale).scalar_subquery()
            ).label("cost"),
        )
        .where(Sale.status == SaleStatus.COMPLETED, Sale.created_at >= start_date)
    )
    if effective_branch:
        query = query.where(Sale.branch_id == effective_branch)

    query = query.group_by("period").order_by("period")
    result = await db.execute(query)

    return [
        {
            "period": str(r.period),
            "revenue": float(r.revenue or 0),
            "tax": float(r.tax or 0),
            "discounts": float(r.discounts or 0),
            "sales_count": int(r.sales_count or 0),
            "cost": float(r.cost or 0),
            "gross_profit": float((r.revenue or 0) - (r.cost or 0)),
        }
        for r in result.all()
    ]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# GET /api/reports/products — sales by product
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@router.get("/products")
async def product_performance_report(
    days: int = Query(30, ge=1, le=365),
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPERADMIN, UserRole.MANAGER)),
):
    start_date = datetime.now(timezone.utc) - timedelta(days=days)
    query = (
        select(
            SaleItem.product_id,
            SaleItem.product_name_snapshot,
            SaleItem.sku_snapshot,
            func.sum(SaleItem.quantity).label("total_qty"),
            func.sum(SaleItem.line_total).label("total_revenue"),
            func.sum(SaleItem.cost_price_snapshot * SaleItem.quantity).label("total_cost"),
        )
        .join(Sale, SaleItem.sale_id == Sale.id)
        .where(Sale.status == SaleStatus.COMPLETED, Sale.created_at >= start_date)
        .group_by(SaleItem.product_id, SaleItem.product_name_snapshot, SaleItem.sku_snapshot)
        .order_by(func.sum(SaleItem.line_total).desc())
        .limit(limit)
    )
    result = await db.execute(query)
    return [
        {
            "product_id": str(r.product_id),
            "name": r.product_name_snapshot,
            "sku": r.sku_snapshot,
            "quantity_sold": float(r.total_qty or 0),
            "revenue": float(r.total_revenue or 0),
            "cost": float(r.total_cost or 0),
            "profit": float((r.total_revenue or 0) - (r.total_cost or 0)),
            "margin_pct": round(
                ((float(r.total_revenue or 0) - float(r.total_cost or 0)) / float(r.total_revenue or 1)) * 100, 1
            ),
        }
        for r in result.all()
    ]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# GET /api/reports/cashier — performance by cashier
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@router.get("/cashier-performance")
async def cashier_performance(
    days: int = Query(30, ge=1, le=365),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPERADMIN, UserRole.MANAGER)),
):
    start_date = datetime.now(timezone.utc) - timedelta(days=days)
    query = (
        select(
            Sale.cashier_id,
            User.full_name,
            func.count(Sale.id).label("sales_count"),
            func.sum(Sale.total_amount).label("total_revenue"),
            func.avg(Sale.total_amount).label("avg_sale_value"),
        )
        .join(User, Sale.cashier_id == User.id)
        .where(Sale.status == SaleStatus.COMPLETED, Sale.created_at >= start_date)
        .group_by(Sale.cashier_id, User.full_name)
        .order_by(func.sum(Sale.total_amount).desc())
    )
    result = await db.execute(query)
    return [
        {
            "cashier_id": str(r.cashier_id),
            "name": r.full_name,
            "sales_count": int(r.sales_count or 0),
            "total_revenue": float(r.total_revenue or 0),
            "avg_sale_value": round(float(r.avg_sale_value or 0), 2),
        }
        for r in result.all()
    ]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# GET /api/reports/export/sales-excel
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@router.get("/export/sales-excel")
async def export_sales_excel(
    date_from: str | None = None,
    date_to: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPERADMIN, UserRole.MANAGER)),
):
    """Export sales data to Excel (.xlsx)."""
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

    query = select(Sale).where(Sale.status == SaleStatus.COMPLETED)
    if date_from:
        query = query.where(Sale.created_at >= datetime.fromisoformat(date_from))
    if date_to:
        query = query.where(Sale.created_at <= datetime.fromisoformat(date_to))
    if current_user.branch_id and current_user.role != UserRole.SUPERADMIN:
        query = query.where(Sale.branch_id == current_user.branch_id)

    result = await db.execute(query.order_by(Sale.created_at.desc()))
    sales = result.scalars().all()

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Sales Report"

    # Styling
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
    thin_border = Border(
        left=Side(style='thin'), right=Side(style='thin'),
        top=Side(style='thin'), bottom=Side(style='thin'),
    )

    headers = ["Invoice", "Date", "Cashier ID", "Payment", "Subtotal", "Tax", "Discount", "Total", "Status"]
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal='center')
        cell.border = thin_border

    for row_num, sale in enumerate(sales, 2):
        ws.cell(row=row_num, column=1, value=sale.invoice_number).border = thin_border
        ws.cell(row=row_num, column=2, value=str(sale.created_at)).border = thin_border
        ws.cell(row=row_num, column=3, value=str(sale.cashier_id)).border = thin_border
        ws.cell(row=row_num, column=4, value=sale.payment_method.value if hasattr(sale.payment_method, 'value') else str(sale.payment_method)).border = thin_border
        ws.cell(row=row_num, column=5, value=float(sale.subtotal)).border = thin_border
        ws.cell(row=row_num, column=6, value=float(sale.tax_amount)).border = thin_border
        ws.cell(row=row_num, column=7, value=float(sale.discount_amount)).border = thin_border
        ws.cell(row=row_num, column=8, value=float(sale.total_amount)).border = thin_border
        ws.cell(row=row_num, column=9, value=sale.status.value if hasattr(sale.status, 'value') else str(sale.status)).border = thin_border

    # Auto width
    for col in ws.columns:
        max_length = max(len(str(cell.value or "")) for cell in col)
        ws.column_dimensions[col[0].column_letter].width = max_length + 2

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)

    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=sales_report.xlsx"},
    )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# GET /api/reports/export/inventory-excel
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@router.get("/export/inventory-excel")
async def export_inventory_excel(
    branch_id: UUID | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPERADMIN, UserRole.MANAGER)),
):
    """Export current inventory to Excel."""
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment

    effective_branch = _branch_filter(current_user, branch_id)
    query = select(Inventory, Product).join(Product, Inventory.product_id == Product.id)
    if effective_branch:
        query = query.where(Inventory.branch_id == effective_branch)

    result = await db.execute(query)
    rows = result.all()

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Inventory Report"

    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="2E7D32", end_color="2E7D32", fill_type="solid")

    headers = ["SKU", "Barcode", "Product", "Quantity", "Reorder Level", "Cost Price", "Selling Price", "Value at Cost", "Value at Retail"]
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal='center')

    for row_num, (inv, prod) in enumerate(rows, 2):
        ws.cell(row=row_num, column=1, value=prod.sku)
        ws.cell(row=row_num, column=2, value=prod.barcode)
        ws.cell(row=row_num, column=3, value=prod.name)
        ws.cell(row=row_num, column=4, value=float(inv.quantity))
        ws.cell(row=row_num, column=5, value=float(inv.reorder_level))
        ws.cell(row=row_num, column=6, value=float(prod.cost_price))
        ws.cell(row=row_num, column=7, value=float(prod.selling_price))
        ws.cell(row=row_num, column=8, value=float(inv.quantity * prod.cost_price))
        ws.cell(row=row_num, column=9, value=float(inv.quantity * prod.selling_price))

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)

    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=inventory_report.xlsx"},
    )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# GET /api/reports/receipt/{sale_id} — PDF receipt
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
@router.get("/receipt/{sale_id}")
async def generate_receipt_pdf(
    sale_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generate a PDF receipt for a sale using WeasyPrint."""
    from sqlalchemy.orm import selectinload
    from weasyprint import HTML

    result = await db.execute(
        select(Sale).options(selectinload(Sale.items)).where(Sale.id == sale_id)
    )
    sale = result.scalar_one_or_none()
    if not sale:
        raise HTTPException(status_code=404, detail="Sale not found")

    html = f"""
    <html><head><style>
        body {{ font-family: 'Courier New', monospace; max-width: 300px; margin: 0 auto; padding: 10px; font-size: 12px; }}
        .center {{ text-align: center; }}
        .line {{ border-top: 1px dashed #000; margin: 5px 0; }}
        table {{ width: 100%; border-collapse: collapse; }}
        td {{ padding: 2px 0; }}
        .right {{ text-align: right; }}
        .bold {{ font-weight: bold; }}
    </style></head><body>
        <div class="center">
            <h2 style="margin:5px 0;">HYPERMARKET</h2>
            <p style="margin:2px 0;">Thank you for shopping!</p>
        </div>
        <div class="line"></div>
        <p><strong>Invoice:</strong> {sale.invoice_number}</p>
        <p><strong>Date:</strong> {sale.created_at.strftime('%Y-%m-%d %H:%M')}</p>
        <p><strong>Payment:</strong> {sale.payment_method.value if hasattr(sale.payment_method, 'value') else sale.payment_method}</p>
        <div class="line"></div>
        <table>
            <tr><td class="bold">Item</td><td class="right bold">Qty</td><td class="right bold">Price</td><td class="right bold">Total</td></tr>
    """
    for item in sale.items:
        html += f"<tr><td>{item.product_name_snapshot[:20]}</td><td class='right'>{item.quantity}</td><td class='right'>{item.unit_price_snapshot}</td><td class='right'>{item.line_total}</td></tr>"

    html += f"""
        </table>
        <div class="line"></div>
        <table>
            <tr><td>Subtotal</td><td class="right">{sale.subtotal}</td></tr>
            <tr><td>Tax</td><td class="right">{sale.tax_amount}</td></tr>
            <tr><td>Discount</td><td class="right">-{sale.discount_amount}</td></tr>
            <tr class="bold"><td>TOTAL</td><td class="right">{sale.total_amount}</td></tr>
        </table>
        <div class="line"></div>
        <table>
            <tr><td>Tendered</td><td class="right">{sale.amount_tendered}</td></tr>
            <tr><td>Change</td><td class="right">{sale.change_due}</td></tr>
        </table>
    """
    if sale.loyalty_points_earned > 0:
        html += f'<p class="center">Points earned: +{sale.loyalty_points_earned}</p>'
    html += '<div class="line"></div><p class="center">Thank you! Visit again.</p></body></html>'

    pdf = HTML(string=html).write_pdf()
    return StreamingResponse(
        io.BytesIO(pdf),
        media_type="application/pdf",
        headers={"Content-Disposition": f"inline; filename=receipt_{sale.invoice_number}.pdf"},
    )
