"""Loyalty tier upgrade Celery task — implemented in Phase 5."""
from app.tasks.celery_app import celery_app


@celery_app.task(name="app.tasks.loyalty_tier.update_loyalty_tiers")
def update_loyalty_tiers():
    """Recalculate customer loyalty tiers nightly."""
    pass
