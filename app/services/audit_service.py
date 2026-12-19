from uuid import UUID
from typing import Literal

from sqlalchemy.orm import Session
from starlette.requests import Request

from app.models.audit_log import AuditLog

AuditStatus = Literal["success", "failure", "denied"]


def record_audit_event(
    db: Session,
    organization_id: UUID,
    actor_user_id: UUID | None,
    action: str,
    status: AuditStatus,
    resource_type: str | None = None,
    resource_id: str | None = None,
    details: dict | None = None,
    request: Request | None = None,
) -> AuditLog:
    """
    Add an audit event to the current database transaction.

    The caller controls commit and rollback.
    Never include passwords, access tokens, API keys,
    or other credentials in details.
    """

    if status not in ("success", "failure", "denied"):
        raise ValueError("Invalid audit status")

    if not action or not action.strip():
        raise ValueError("Audit action cannot be empty")

    ip_address = None
    user_agent = None
    request_id = None

    if request is not None:
        if request.client:
            ip_address = request.client.host

        user_agent = request.headers.get("user-agent")
        request_id = request.headers.get("x-request-id")

    audit_log = AuditLog(
        organization_id=organization_id,
        actor_user_id=actor_user_id,
        action=action.strip(),
        resource_type=resource_type,
        resource_id=resource_id,
        status=status,
        details=details or {},
        ip_address=ip_address,
        user_agent=user_agent[:2000] if user_agent else None,
        request_id=request_id[:100] if request_id else None,
    )

    db.add(audit_log)

    return audit_log
