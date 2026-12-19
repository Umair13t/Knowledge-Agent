import os

from celery import Celery

REDIS_URL = os.getenv(
    "REDIS_URL",
    "redis://cka-redis:6379/0",
)

celery_app = Celery(
    "company_knowledge_agent",
    broker=REDIS_URL,
    backend=REDIS_URL,
    include=[
        "app.tasks.recovery_tasks",
        "app.tasks.document_tasks",
        "app.tasks.outbox_tasks",
        "app.tasks.cleanup_tasks",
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
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    broker_connection_retry_on_startup=True,
    beat_schedule={
        "recover-stale-document-jobs-every-minute": {
            "task": "jobs.recover_stale",
            "schedule": 60.0,
        },
        "dispatch-outbox-events-every-10-seconds": {
            "task": "outbox.dispatch",
            "schedule": 10.0,
        },
    },
)
