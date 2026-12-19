from enum import Enum

from fastapi import Depends, HTTPException

from app.api.dependencies import get_current_user


class Role(str, Enum):
    OWNER = "owner"
    ADMIN = "admin"
    MEMBER = "member"


ROLE_PERMISSIONS = {
    Role.OWNER: ["*"],
    Role.ADMIN: [
        "users:read",
        "audit:read",
        "users:manage",
        "documents:read",
        "documents:write",
        "documents:delete",
        "chat:use",
        "agent:approve",
    ],
    Role.MEMBER: [
        "documents:read",
        "chat:use",
    ],
}


def check_user_permission(user, permission: str) -> bool:
    try:
        role = Role(user.role)
    except (ValueError, TypeError):
        return False

    permissions = ROLE_PERMISSIONS.get(role, [])

    return "*" in permissions or permission in permissions


def require_permission(permission: str):
    def checker(user=Depends(get_current_user)):
        if not check_user_permission(user, permission):
            raise HTTPException(
                status_code=403,
                detail="Permission denied",
            )

        return user

    return checker
