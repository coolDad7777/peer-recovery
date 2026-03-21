"""Dependency injection helpers for authentication and authorization."""
from typing import Optional

from peer_recovery.auth.rbac import Role


class MissingAuthError(Exception):
    """Raised when authentication is required but missing."""

    pass


class InsufficientPermissionError(Exception):
    """Raised when user lacks required permissions."""

    pass


def get_user_from_request(request_state) -> Optional[str]:
    """Extract user ID from request state."""
    if not hasattr(request_state, "user_id"):
        return None
    return request_state.user_id


def get_user_role_from_request(request_state) -> Optional[str]:
    """Extract user role from request state."""
    if not hasattr(request_state, "user_role"):
        return None
    return request_state.user_role


def require_auth(request_state) -> str:
    """
    Require authentication.

    Returns:
        User ID

    Raises:
        MissingAuthError: If not authenticated
    """
    user_id = get_user_from_request(request_state)
    if not user_id:
        raise MissingAuthError("Authentication required")
    return user_id


def require_role(request_state, *allowed_roles: str | Role) -> str:
    """
    Require authentication and specific role.

    Args:
        request_state: Request state
        allowed_roles: One or more allowed roles

    Returns:
        User ID

    Raises:
        MissingAuthError: If not authenticated
        InsufficientPermissionError: If role not in allowed_roles
    """
    user_id = require_auth(request_state)
    user_role = get_user_role_from_request(request_state)

    if not user_role:
        raise MissingAuthError("User role not available")

    # Convert string roles to Role enum
    role_set = set()
    for role in allowed_roles:
        if isinstance(role, str):
            role_set.add(role)
        else:
            role_set.add(role.value)

    if user_role not in role_set:
        raise InsufficientPermissionError(
            f"User role '{user_role}' not in allowed roles: {role_set}"
        )

    return user_id


def require_totp_verified(request_state) -> str:
    """
    Require authentication with TOTP verified.

    Returns:
        User ID

    Raises:
        MissingAuthError: If not authenticated or TOTP not verified
    """
    user_id = require_auth(request_state)
    totp_verified = getattr(request_state, "totp_verified", False)

    if not totp_verified:
        raise MissingAuthError("Two-factor authentication required")

    return user_id


def require_supervisor(request_state) -> str:
    """Require supervisor or administrator role."""
    return require_role(request_state, Role.SUPERVISOR.value, Role.ADMINISTRATOR.value)


def require_administrator(request_state) -> str:
    """Require administrator role."""
    return require_role(request_state, Role.ADMINISTRATOR.value)
