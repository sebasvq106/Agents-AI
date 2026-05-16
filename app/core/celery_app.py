from celery import Celery
from celery.schedules import crontab
from app.core.config import settings

celery_app = Celery(
    "agentia",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=[
        "app.core.tasks.subscription_tasks",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="America/Costa_Rica",
    enable_utc=True,
    beat_schedule={
        # Corre todos los días a las 9 AM hora CR
        "check-subscriptions-daily": {
            "task": "app.core.tasks.subscription_tasks.check_subscriptions",
            "schedule": crontab(hour=9, minute=0),
        },
    },
)
