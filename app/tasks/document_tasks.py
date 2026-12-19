import logging
from datetime import datetime, timezone, timedelta
from uuid import UUID

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.document import Document
from app.models.document_processing_job import DocumentProcessingJob
from app.services.document_processor import process_document
from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)

STALE_JOB_TIMEOUT = timedelta(minutes=30)


@celery_app.task(
    bind=True,
    name="documents.process",
    max_retries=3,
    default_retry_delay=30,
)
def process_document_task(self, job_id: str):
    db = SessionLocal()

    try:
        job_uuid = UUID(job_id)

        job = db.scalar(
            select(DocumentProcessingJob)
            .where(DocumentProcessingJob.id == job_uuid)
            .with_for_update()
        )

        if job is None:
            return {"status": "job_not_found"}

        if job.status == "completed":
            return {"job_id": job_id, "status": "already_completed"}

        now = datetime.now(timezone.utc)

        if (
            job.status == "processing"
            and job.started_at is not None
            and job.started_at > now - STALE_JOB_TIMEOUT
        ):
            return {"job_id": job_id, "status": "already_processing"}

        document = db.get(Document, job.document_id)

        if document is None:
            job.status = "failed"
            job.error_message = "Associated document not found"
            job.completed_at = now
            db.commit()
            return {"status": "document_not_found"}

        job.status = "processing"
        job.started_at = now
        job.retry_count = self.request.retries
        job.error_message = None
        job.completed_at = None
        document.status = "processing"
        db.commit()

        try:
            process_document(db, document)

            job = db.scalar(
                select(DocumentProcessingJob)
                .where(DocumentProcessingJob.id == job_uuid)
                .with_for_update()
            )

            document = db.get(Document, job.document_id)

            if document is None:
                raise ValueError("Document disappeared during processing")

            document.status = "completed"
            job.status = "completed"
            job.retry_count = self.request.retries
            job.error_message = None
            job.completed_at = datetime.now(timezone.utc)

            db.commit()

            return {
                "job_id": job_id,
                "document_id": str(document.id),
                "status": "completed",
            }

        except Exception as exc:
            db.rollback()

            job = db.scalar(
                select(DocumentProcessingJob)
                .where(DocumentProcessingJob.id == job_uuid)
                .with_for_update()
            )

            if job is None:
                raise

            document = db.get(Document, job.document_id)

            if self.request.retries < self.max_retries:
                job.status = "retrying"
                job.retry_count = self.request.retries + 1
                job.error_message = str(exc)[:4000]
                db.commit()

                raise self.retry(
                    exc=exc,
                    countdown=30 * (2**self.request.retries),
                )

            job.status = "failed"
            job.retry_count = self.request.retries
            job.error_message = str(exc)[:4000]
            job.completed_at = datetime.now(timezone.utc)

            if document:
                document.status = "failed"

            db.commit()
            logger.exception("Document processing permanently failed: %s", job_id)
            raise

    except (ValueError, TypeError):
        logger.exception("Invalid document processing job ID: %s", job_id)
        raise

    finally:
        db.close()
