from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.db.session import get_db
from app.models.organization import Organization
from app.schemas.organization import OrganizationCreate, OrganizationResponse

router = APIRouter(prefix="/organizations", tags=["Organizations"])


@router.post("/", response_model=OrganizationResponse, status_code=201)
def create_organization(data: OrganizationCreate, db: Session = Depends(get_db)):
    slug = data.slug.lower().strip()

    existing = db.scalar(select(Organization).where(Organization.slug == slug))

    if existing:
        raise HTTPException(409, "Organization slug already exists")

    organization = Organization(name=data.name.strip(), slug=slug)

    db.add(organization)
    db.commit()
    db.refresh(organization)

    return OrganizationResponse(
        id=str(organization.id), name=organization.name, slug=organization.slug
    )
