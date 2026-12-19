from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.permissions import require_permission
from app.db.session import get_db
from app.models.audit_log import AuditLog
from app.models.user import User
from app.schemas.audit import AuditLogListResponse

router = APIRouter(
    prefix="/audit-logs",
    tags=["Audit Logs"],
)


@router.get("/", response_model=AuditLogListResponse)
def get_audit_logs(
    action: str | None = Query(default=None, max_length=100),
    status: Literal["success", "failure", "denied"] | None = None,
    actor_user_id: UUID | None = None,
    resource_type: str | None = Query(default=None, max_length=100),
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(require_permission("audit:read")),
):
    filters = [
        AuditLog.organization_id == user.organization_id,
    ]

    if action:
        filters.append(AuditLog.action == action)

    if status:
        filters.append(AuditLog.status == status)

    if actor_user_id:
        filters.append(AuditLog.actor_user_id == actor_user_id)

    if resource_type:
        filters.append(AuditLog.resource_type == resource_type)

    if start_date:
        filters.append(AuditLog.created_at >= start_date)

    if end_date:
        filters.append(AuditLog.created_at <= end_date)

    total = db.scalar(select(func.count(AuditLog.id)).where(*filters)) or 0

    logs = db.scalars(
        select(AuditLog)
        .where(*filters)
        .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()

    return AuditLogListResponse(
        items=logs,
        total=total,
        limit=limit,
        offset=offset,
    )
