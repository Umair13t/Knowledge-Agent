from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.permissions import require_permission
from app.db.session import get_db
from app.models.document_processing_job import DocumentProcessingJob
from app.models.user import User
from app.schemas.document_processing_job import (
    DocumentProcessingJobResponse,
)

router = APIRouter(prefix="/jobs", tags=["Processing Jobs"])


@router.get("/")
def list_jobs(
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    status: str | None = Query(None, max_length=30),
    user: User = Depends(require_permission("documents:read")),
    db: Session = Depends(get_db),
):
    filters = [DocumentProcessingJob.organization_id == user.organization_id]

    if status:
        filters.append(DocumentProcessingJob.status == status)

    total = db.scalar(select(func.count(DocumentProcessingJob.id)).where(*filters)) or 0

    jobs = db.scalars(
        select(DocumentProcessingJob)
        .where(*filters)
        .order_by(DocumentProcessingJob.created_at.desc())
        .offset(offset)
        .limit(limit)
    ).all()

    return {
        "items": jobs,
        "total": total,
        "offset": offset,
        "limit": limit,
        "has_more": offset + len(jobs) < total,
    }


@router.get("/{job_id}", response_model=DocumentProcessingJobResponse)
def get_job(
    job_id: UUID,
    user: User = Depends(require_permission("documents:read")),
    db: Session = Depends(get_db),
):
    job = db.scalar(
        select(DocumentProcessingJob).where(
            DocumentProcessingJob.id == job_id,
            DocumentProcessingJob.organization_id == user.organization_id,
        )
    )

    if job is None:
        raise HTTPException(404, "Processing job not found")

    return job
