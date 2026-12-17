from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.organization import Organization
from app.models.user import User
from app.schemas.auth import RegisterRequest, LoginRequest, TokenResponse
from app.core.security import hash_password, verify_password, create_access_token

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse)
def register(data: RegisterRequest, db: Session = Depends(get_db)):

    organization = db.scalar(
        select(Organization).where(Organization.slug == data.organization_slug)
    )

    if not organization:
        raise HTTPException(404, "Organization not found")

    existing_user = db.scalar(
        select(User).where(
            User.organization_id == organization.id, User.email == data.email
        )
    )

    if existing_user:
        raise HTTPException(409, "Email already registered")

    user = User(
        organization_id=organization.id,
        name=data.name,
        email=str(data.email).lower(),
        password_hash=hash_password(data.password),
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(str(user.id), str(user.organization_id))

    return TokenResponse(access_token=token)


@router.post("/login", response_model=TokenResponse)
def login(data: LoginRequest, db: Session = Depends(get_db)):

    user = db.scalar(
        select(User)
        .join(Organization)
        .where(
            Organization.slug == data.organization_slug,
            User.email == str(data.email).lower(),
        )
    )

    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(401, "Invalid credentials")

    token = create_access_token(str(user.id), str(user.organization_id))

    return TokenResponse(access_token=token)
