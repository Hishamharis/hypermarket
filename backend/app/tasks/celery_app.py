"""Celery application configuration."""
from celery import Celery
from celery.schedules import crontab
import os

# Read Redis URL from environment
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")

celery_app = Celery(
    "hypermarket",
    broker=REDIS_URL,
    backend=REDIS_URL,
    include=[
        "app.tasks.stock_alerts",
        "app.tasks.loyalty_tier",
        "app.tasks.email_po",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
)

# Beat schedule
celery_app.conf.beat_schedule = {
    "check-low-stock-every-30-min": {
        "task": "app.tasks.stock_alerts.check_low_stock",
        "schedule": crontab(minute="*/30"),
    },
    "update-loyalty-tiers-nightly": {
        "task": "app.tasks.loyalty_tier.update_loyalty_tiers",
        "schedule": crontab(hour=2, minute=0),
    },
}
