"""Email PO Celery task — implemented in Phase 5."""
from app.tasks.celery_app import celery_app


@celery_app.task(name="app.tasks.email_po.send_po_email")
def send_po_email(po_id: str):
    """Send purchase order email to supplier."""
    pass
