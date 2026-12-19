from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.user import User
from app.api.dependencies import get_current_user
from app.core.permissions import Role
from app.core.security import hash_password
from app.services.audit_service import record_audit_event
from fastapi import APIRouter, Depends, HTTPException, Query, status
from app.schemas.users import (
    UserCreateRequest,
    UserRoleUpdateRequest,
    UserResponse,
)

router = APIRouter(prefix="/users", tags=["User Management"])


def require_owner_or_admin(user: User):
    if user.role not in (Role.OWNER.value, Role.ADMIN.value):
        raise HTTPException(status_code=403, detail="Permission denied")


@router.get("/", response_model=list[UserResponse])
def list_users(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_owner_or_admin(current_user)

    statement = select(User).where(User.organization_id == current_user.organization_id)

    if current_user.role == Role.ADMIN.value:
        statement = statement.where(User.role == Role.MEMBER.value)

    statement = (
        statement.order_by(User.created_at.desc(), User.id).offset(offset).limit(limit)
    )

    return db.scalars(statement).all()


@router.post("/", response_model=UserResponse, status_code=201)
def create_user(
    data: UserCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_owner_or_admin(current_user)

    if current_user.role == Role.ADMIN.value and data.role != Role.MEMBER.value:
        raise HTTPException(403, "Admins can only create members")

    email = str(data.email).strip().lower()

    existing = db.scalar(
        select(User).where(
            User.organization_id == current_user.organization_id,
            User.email == email,
        )
    )

    if existing:
        raise HTTPException(409, "User already exists")

    new_user = User(
        organization_id=current_user.organization_id,
        name=data.name.strip(),
        email=email,
        password_hash=hash_password(data.password),
        role=data.role,
    )

    db.add(new_user)
    db.flush()

    record_audit_event(
        db,
        current_user.organization_id,
        current_user.id,
        "user.create",
        "success",
        "user",
        str(new_user.id),
        {"email": email, "role": new_user.role},
    )
    try:
        db.commit()
        db.refresh(new_user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "User already exists")

    return new_user


@router.patch("/{user_id}/role", response_model=UserResponse)
def update_user_role(
    user_id: UUID,
    data: UserRoleUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role != Role.OWNER.value:
        raise HTTPException(403, "Only owner can change user roles")

    target = db.scalar(
        select(User).where(
            User.id == user_id,
            User.organization_id == current_user.organization_id,
        )
    )

    if not target:
        raise HTTPException(404, "User not found")

    if target.role == Role.OWNER.value:
        raise HTTPException(403, "Owner role cannot be changed")
    old_role = target.role
    target.role = data.role
    record_audit_event(
        db,
        current_user.organization_id,
        current_user.id,
        "user.role_update",
        "success",
        "user",
        str(target.id),
        {"old_role": old_role, "new_role": data.role},
    )
    db.commit()
    db.refresh(target)

    return target


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(
    user_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_owner_or_admin(current_user)

    target = db.scalar(
        select(User).where(
            User.id == user_id,
            User.organization_id == current_user.organization_id,
        )
    )

    if not target:
        raise HTTPException(404, "User not found")

    if target.role == Role.OWNER.value:
        raise HTTPException(403, "Owner cannot be deleted")

    if current_user.role == Role.ADMIN.value and target.role != Role.MEMBER.value:
        raise HTTPException(403, "Admins can only delete members")

    if target.id == current_user.id:
        raise HTTPException(403, "You cannot delete your own account")
    target_id = str(target.id)
    target_email = target.email
    record_audit_event(
        db,
        current_user.organization_id,
        current_user.id,
        "user.delete",
        "success",
        "user",
        target_id,
        {"email": target_email, "role": target.role},
    )
    db.delete(target)
    db.commit()
