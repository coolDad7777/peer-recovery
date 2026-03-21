"""Role-based access control (RBAC)."""
from enum import Enum
from typing import Set


class Role(str, Enum):
    """User roles."""

    PEER = "peer"
    SUPERVISOR = "supervisor"
    ADMINISTRATOR = "administrator"


# Permission matrix: Action -> Set of allowed roles
PERMISSIONS = {
    "read_own_clients": {Role.PEER, Role.SUPERVISOR, Role.ADMINISTRATOR},
    "read_all_clients": {Role.SUPERVISOR, Role.ADMINISTRATOR},
    "export_records": {Role.SUPERVISOR, Role.ADMINISTRATOR},
    "approve_escalation": {Role.SUPERVISOR, Role.ADMINISTRATOR},
    "manage_users": {Role.ADMINISTRATOR},
    "view_audit_logs": {Role.ADMINISTRATOR},
    "manage_consent": {Role.SUPERVISOR, Role.ADMINISTRATOR},
}


def has_permission(role: str | Role, permission: str) -> bool:
    """
    Check if a role has permission for an action.

    Args:
        role: User role
        permission: Permission to check

    Returns:
        True if role has permission
    """
    if isinstance(role, str):
        try:
            role = Role(role)
        except ValueError:
            return False

    allowed_roles = PERMISSIONS.get(permission, set())
    return role in allowed_roles


def require_roles(*required_roles: str | Role) -> callable:
    """
    Create a permission checker for a set of required roles.

    Args:
        required_roles: One or more roles that are allowed

    Returns:
        Checker function
    """
    role_set = set()
    for role in required_roles:
        if isinstance(role, str):
            role_set.add(Role(role))
        else:
            role_set.add(role)

    def check(user_role: str | Role) -> bool:
        if isinstance(user_role, str):
            user_role = Role(user_role)
        return user_role in role_set

    return check
