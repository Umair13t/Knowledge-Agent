import logging
from datetime import datetime, timezone, timedelta

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.document_processing_job import DocumentProcessingJob
from app.models.document import Document
from app.models.outbox_event import OutboxEvent
from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)

STALE_JOB_TIMEOUT = timedelta(minutes=30)
BATCH_SIZE = 50


@celery_app.task(name="jobs.recover_stale")
def recover_stale_jobs():
    db = SessionLocal()
    recovered = 0
    failed = 0

    try:
        cutoff = datetime.now(timezone.utc) - STALE_JOB_TIMEOUT

        jobs = db.scalars(
            select(DocumentProcessingJob)
            .where(
                DocumentProcessingJob.status.in_(["processing", "retrying"]),
                DocumentProcessingJob.started_at < cutoff,
            )
            .order_by(DocumentProcessingJob.started_at.asc())
            .limit(BATCH_SIZE)
            .with_for_update(skip_locked=True)
        ).all()

        for job in jobs:
            document = db.get(Document, job.document_id)

            if document is None:
                job.status = "failed"
                job.error_message = "Document missing during stale-job recovery"
                job.completed_at = datetime.now(timezone.utc)
                failed += 1
                continue

            job.status = "queued"
            job.started_at = None
            job.completed_at = None
            job.error_message = "Recovered after stale processing timeout"

            document.status = "queued"

            db.add(
                OutboxEvent(
                    event_type="document.process",
                    payload={"job_id": str(job.id)},
                    status="pending",
                )
            )

            recovered += 1

        db.commit()

        return {
            "recovered": recovered,
            "failed": failed,
        }

    except Exception:
        db.rollback()
        logger.exception("Stale job recovery failed")
        raise

    finally:
        db.close()
