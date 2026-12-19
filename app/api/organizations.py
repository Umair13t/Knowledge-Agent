from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.organization import Organization
from app.models.user import User
from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.api.dependencies import get_current_user
from app.schemas.organization import (
    OrganizationCreate,
    OrganizationResponse,
)

router = APIRouter(prefix="/organizations", tags=["Organizations"])


@router.post("/", response_model=OrganizationResponse, status_code=201)
def create_organization(
    data: OrganizationCreate,
    db: Session = Depends(get_db),
):
    slug = data.slug.lower().strip()

    existing = db.scalar(select(Organization).where(Organization.slug == slug))

    if existing:
        raise HTTPException(409, "Organization slug already exists")

    organization = Organization(
        name=data.name.strip(),
        slug=slug,
    )

    db.add(organization)
    db.commit()
    db.refresh(organization)

    return organization


@router.get("/me", response_model=OrganizationResponse)
def get_my_organization(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    organization = db.get(Organization, current_user.organization_id)

    if not organization:
        raise HTTPException(404, "Organization not found")

    return organization


@router.get("/me/stats")
def get_organization_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = current_user.organization_id

    total_users = (
        db.scalar(select(func.count(User.id)).where(User.organization_id == org_id))
        or 0
    )

    total_documents = (
        db.scalar(
            select(func.count(Document.id)).where(Document.organization_id == org_id)
        )
        or 0
    )

    processed_documents = (
        db.scalar(
            select(func.count(Document.id)).where(
                Document.organization_id == org_id,
                Document.status == "processed",
            )
        )
        or 0
    )

    total_chunks = (
        db.scalar(
            select(func.count(DocumentChunk.id))
            .join(Document, Document.id == DocumentChunk.document_id)
            .where(Document.organization_id == org_id)
        )
        or 0
    )

    storage_bytes = (
        db.scalar(
            select(func.coalesce(func.sum(Document.file_size), 0)).where(
                Document.organization_id == org_id
            )
        )
        or 0
    )

    return {
        "total_users": total_users,
        "total_documents": total_documents,
        "processed_documents": processed_documents,
        "total_chunks": total_chunks,
        "storage_bytes": storage_bytes,
        "storage_mb": round(storage_bytes / (1024 * 1024), 2),
    }
