from pathlib import Path
from uuid import UUID
from app.models.outbox_event import OutboxEvent
from datetime import datetime, timezone
from typing import Literal
from app.models.outbox_event import OutboxEvent
from fastapi import Request
from app.services.audit_service import record_audit_event
from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
    Query,
)
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.permissions import require_permission
from app.db.session import get_db
from app.models.document import Document
from app.models.document_processing_job import DocumentProcessingJob
from app.models.user import User
from app.schemas.document import DocumentResponse
from app.services.document_hash import calculate_sha256
from app.services.document_storage import (
    ALLOWED_EXTENSIONS,
    MAX_FILE_SIZE,
    save_document,
    delete_document_file,
)
from app.tasks.document_tasks import process_document_task

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.post("/", response_model=DocumentResponse, status_code=201)
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    user: User = Depends(require_permission("documents:write")),
    db: Session = Depends(get_db),
):
    # 1. Validate file type
    extension = Path(file.filename or "").suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(400, "Only PDF and DOCX files are allowed")

    if file.content_type not in (
        ALLOWED_EXTENSIONS[extension],
        "application/octet-stream",
    ):
        raise HTTPException(400, "Invalid file content type")

    # 2. Read file content
    file_content = await file.read()

    if not file_content:
        raise HTTPException(400, "File cannot be empty")

    if len(file_content) > MAX_FILE_SIZE:
        raise HTTPException(413, "Maximum file size is 10 MB")

    # 3. Calculate SHA-256
    sha256 = calculate_sha256(file_content)

    # 4. Check duplicate within organization
    existing_document = db.scalar(
        select(Document.id).where(
            Document.organization_id == user.organization_id,
            Document.sha256 == sha256,
        )
    )

    if existing_document:
        await file.close()
        raise HTTPException(
            status_code=409,
            detail="This document has already been uploaded",
        )

    # 5. Reset file pointer
    await file.seek(0)

    # 6. Save physical file
    file_data = await save_document(user.organization_id, file)

    # 7. Create database record
    document = Document(
        organization_id=user.organization_id,
        uploaded_by=user.id,
        filename=file_data["filename"],
        storage_key=file_data["storage_key"],
        content_type=file_data["content_type"],
        file_size=file_data["file_size"],
        sha256=sha256,
        status="queued",
    )

    try:
        db.add(document)
        db.flush()

        job = DocumentProcessingJob(
            organization_id=user.organization_id,
            document_id=document.id,
            status="queued",
        )

        db.add(job)
        db.flush()

        job.task_id = str(job.id)

        outbox_event = OutboxEvent(
            event_type="document.process",
            payload={
                "job_id": str(job.id),
            },
            status="pending",
        )

        db.add(outbox_event)
        record_audit_event(
            db,
            user.organization_id,
            user.id,
            "document.upload",
            "success",
            "document",
            str(document.id),
            {
                "filename": document.filename,
                "file_size": document.file_size,
                "job_id": str(job.id),
            },
            request,
        )
        db.commit()
        db.refresh(document)

    except IntegrityError as exc:
        db.rollback()
        delete_document_file(file_data["storage_key"])

        if "uq_documents_org_sha256" in str(exc.orig):
            raise HTTPException(
                status_code=409,
                detail="This document has already been uploaded",
            ) from exc

        raise HTTPException(
            status_code=500,
            detail="Document could not be saved",
        ) from exc

    except Exception as exc:
        db.rollback()
        delete_document_file(file_data["storage_key"])

        raise HTTPException(
            status_code=500,
            detail="Document processing job could not be created",
        ) from exc

    return document


@router.get("/")
def list_documents(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=255),
    status_filter: str | None = Query(default=None, alias="status"),
    sort_order: Literal["asc", "desc"] = "desc",
    user: User = Depends(require_permission("documents:read")),
    db: Session = Depends(get_db),
):
    filters = [Document.organization_id == user.organization_id]

    if search and search.strip():
        filters.append(Document.filename.ilike(f"%{search.strip()}%"))

    if status_filter:
        filters.append(Document.status == status_filter)

    total = db.scalar(select(func.count(Document.id)).where(*filters)) or 0

    ordering = (
        Document.created_at.asc() if sort_order == "asc" else Document.created_at.desc()
    )

    documents = db.scalars(
        select(Document)
        .where(*filters)
        .order_by(ordering, Document.id)
        .offset(offset)
        .limit(limit)
    ).all()

    return {
        "items": documents,
        "total": total,
        "offset": offset,
        "limit": limit,
        "has_more": offset + len(documents) < total,
    }


@router.get("/{document_id}", response_model=DocumentResponse)
def get_document(
    document_id: UUID,
    user: User = Depends(require_permission("documents:read")),
    db: Session = Depends(get_db),
):
    document = db.scalar(
        select(Document).where(
            Document.id == document_id,
            Document.organization_id == user.organization_id,
        )
    )

    if not document:
        raise HTTPException(404, "Document not found")

    return document


@router.delete("/{document_id}")
def remove_document(
    document_id: UUID,
    request: Request,
    user: User = Depends(require_permission("documents:delete")),
    db: Session = Depends(get_db),
):
    document = db.scalar(
        select(Document).where(
            Document.id == document_id,
            Document.organization_id == user.organization_id,
        )
    )

    if not document:
        raise HTTPException(404, "Document not found")

    storage_key = document.storage_key
    audit_log = record_audit_event(
        db,
        user.organization_id,
        user.id,
        "document.delete",
        "success",
        "document",
        str(document.id),
        {
            "filename": document.filename,
            "file_cleanup": "pending",
        },
        request,
    )
    try:
        audit_log.details = {
            **(audit_log.details or {}),
            "file_cleanup": "queued",
        }

        db.add(
            OutboxEvent(
                event_type="file.cleanup",
                payload={
                    "storage_key": storage_key,
                    "document_id": str(document.id),
                },
                status="pending",
            )
        )
        db.delete(document)
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Document deletion failed",
        ) from exc

    try:
        delete_document_file(storage_key)
        audit_log.details = {
            **(audit_log.details or {}),
            "file_cleanup": "completed",
        }
        db.commit()
        return {"message": "Document deleted successfully"}

    except OSError:
        db.rollback()
        return {
            "message": "Document deleted successfully",
            "document_id": str(document.id),
            "file_cleanup": "queued",
        }
