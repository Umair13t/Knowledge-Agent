import logging
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.outbox_event import OutboxEvent
from app.tasks.celery_app import celery_app
from app.tasks.document_tasks import process_document_task
from app.tasks.cleanup_tasks import cleanup_document_file_task

logger = logging.getLogger(__name__)

MAX_DISPATCH_RETRIES = 10
BATCH_SIZE = 50


@celery_app.task(name="outbox.dispatch")
def dispatch_outbox_events():
    db = SessionLocal()
    dispatched = 0
    failed = 0

    try:
        events = db.scalars(
            select(OutboxEvent)
            .where(OutboxEvent.status == "pending")
            .order_by(OutboxEvent.created_at)
            .limit(BATCH_SIZE)
            .with_for_update(skip_locked=True)
        ).all()

        for event in events:
            try:
                if event.event_type == "document.process":
                    job_id = event.payload.get("job_id")

                    if not job_id:
                        raise ValueError("Missing job_id in outbox payload")

                    UUID(str(job_id))

                    process_document_task.apply_async(
                        args=[str(job_id)],
                        task_id=str(job_id),
                    )

                elif event.event_type == "file.cleanup":
                    storage_key = event.payload.get("storage_key")

                    if not storage_key:
                        raise ValueError("Missing storage_key in cleanup event")

                    cleanup_document_file_task.apply_async(args=[storage_key])

                else:
                    event.status = "failed"
                    event.last_error = "Unsupported outbox event type"
                    failed += 1
                    continue

                event.status = "dispatched"
                event.dispatched_at = datetime.now(timezone.utc)
                event.last_error = None
                dispatched += 1

            except Exception as exc:
                event.retry_count += 1
                event.last_error = str(exc)[:4000]

                if event.retry_count >= MAX_DISPATCH_RETRIES:
                    event.status = "failed"
                    failed += 1

                logger.exception(
                    "Outbox dispatch failed for event %s",
                    event.id,
                )

        db.commit()

        return {
            "dispatched": dispatched,
            "failed": failed,
        }

    except Exception:
        db.rollback()
        logger.exception("Outbox dispatcher failed")
        raise

    finally:
        db.close()
