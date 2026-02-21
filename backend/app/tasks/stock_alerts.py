"""Low stock alert Celery task — implemented in Phase 2."""
from app.tasks.celery_app import celery_app


@celery_app.task(name="app.tasks.stock_alerts.check_low_stock")
def check_low_stock():
    """Check for low stock products and create alerts."""
    pass
