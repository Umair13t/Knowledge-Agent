from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.security import (
    create_access_token,
    hash_password,
    verify_password,
)
from app.db.session import get_db
from app.models.organization import Organization
from app.models.user import User
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse
from app.schemas.users import UserResponse
from app.services.audit_service import record_audit_event

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse)
def register(
    data: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    organization = db.scalar(
        select(Organization).where(Organization.slug == data.organization_slug)
    )

    if not organization:
        raise HTTPException(404, "Organization not found")

    email = str(data.email).lower()

    existing_user = db.scalar(
        select(User).where(
            User.organization_id == organization.id,
            User.email == email,
        )
    )

    if existing_user:
        record_audit_event(
            db,
            organization.id,
            None,
            "auth.register",
            "denied",
            "user",
            None,
            {"reason": "email_already_registered"},
            request,
        )
        db.commit()
        raise HTTPException(409, "Email already registered")

    user = User(
        organization_id=organization.id,
        name=data.name,
        email=email,
        password_hash=hash_password(data.password),
    )

    db.add(user)
    db.flush()

    record_audit_event(
        db,
        organization.id,
        user.id,
        "auth.register",
        "success",
        "user",
        str(user.id),
        {"email": email},
        request,
    )

    db.commit()
    db.refresh(user)

    token = create_access_token(str(user.id), str(user.organization_id))
    return TokenResponse(access_token=token)


@router.get("/me", response_model=UserResponse)
def get_me(
    current_user: User = Depends(get_current_user),
):
    return current_user


@router.post("/login", response_model=TokenResponse)
def login(
    data: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    organization = db.scalar(
        select(Organization).where(Organization.slug == data.organization_slug)
    )

    user = None
    if organization:
        user = db.scalar(
            select(User).where(
                User.organization_id == organization.id,
                User.email == str(data.email).lower(),
            )
        )

    valid_credentials = (
        user is not None
        and verify_password(data.password, user.password_hash)
        and user.is_active
    )

    if not valid_credentials:
        if organization:
            record_audit_event(
                db,
                organization.id,
                None,
                "auth.login",
                "denied",
                "user",
                None,
                {"reason": "invalid_credentials_or_inactive_account"},
                request,
            )
            db.commit()

        raise HTTPException(401, "Invalid credentials")

    record_audit_event(
        db,
        organization.id,
        user.id,
        "auth.login",
        "success",
        "user",
        str(user.id),
        {},
        request,
    )
    db.commit()

    token = create_access_token(str(user.id), str(user.organization_id))
    return TokenResponse(access_token=token)
