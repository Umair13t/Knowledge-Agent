import logging

from celery import shared_task

from app.services.document_storage import delete_document_file

logger = logging.getLogger(__name__)


@shared_task(
    bind=True,
    name="files.cleanup",
    max_retries=10,
    autoretry_for=(OSError,),
    retry_backoff=60,
    retry_jitter=True,
)
def cleanup_document_file_task(self, storage_key: str):
    if not storage_key or not storage_key.strip():
        raise ValueError("Invalid storage key")

    try:
        delete_document_file(storage_key)
    except FileNotFoundError:
        pass

    logger.info("Document file cleanup completed: %s", storage_key)

    return {
        "status": "completed",
        "storage_key": storage_key,
    }
