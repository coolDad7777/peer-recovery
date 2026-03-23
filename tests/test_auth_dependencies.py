"""Tests for authentication dependency helpers."""
import pytest

from peer_recovery.auth.dependencies import (
    require_auth,
    require_role,
    require_totp_verified,
    require_supervisor,
    require_administrator,
    MissingAuthError,
    InsufficientPermissionError,
)


class MockState:
    def __init__(self, user_id=None, user_role=None, totp_verified=False):
        if user_id is not None:
            self.user_id = user_id
        if user_role is not None:
            self.user_role = user_role
        self.totp_verified = totp_verified


def test_require_auth_returns_user_id():
    state = MockState(user_id="user-123", user_role="peer")
    assert require_auth(state) == "user-123"


def test_require_auth_raises_when_missing():
    state = MockState()
    with pytest.raises(MissingAuthError):
        require_auth(state)


def test_require_role_allows_correct_role():
    state = MockState(user_id="user-123", user_role="supervisor")
    assert require_role(state, "supervisor") == "user-123"


def test_require_role_denies_wrong_role():
    state = MockState(user_id="user-123", user_role="peer")
    with pytest.raises(InsufficientPermissionError):
        require_role(state, "supervisor")


def test_require_role_multiple_allowed():
    state = MockState(user_id="user-123", user_role="supervisor")
    assert require_role(state, "supervisor", "administrator") == "user-123"


def test_require_role_no_auth():
    state = MockState()
    with pytest.raises(MissingAuthError):
        require_role(state, "peer")


def test_require_totp_verified_success():
    state = MockState(user_id="user-123", user_role="peer", totp_verified=True)
    assert require_totp_verified(state) == "user-123"


def test_require_totp_verified_fails_when_not_verified():
    state = MockState(user_id="user-123", user_role="peer", totp_verified=False)
    with pytest.raises(MissingAuthError):
        require_totp_verified(state)


def test_require_supervisor_allows_supervisor():
    state = MockState(user_id="user-123", user_role="supervisor")
    assert require_supervisor(state) == "user-123"


def test_require_supervisor_allows_admin():
    state = MockState(user_id="user-123", user_role="administrator")
    assert require_supervisor(state) == "user-123"


def test_require_supervisor_denies_peer():
    state = MockState(user_id="user-123", user_role="peer")
    with pytest.raises(InsufficientPermissionError):
        require_supervisor(state)


def test_require_administrator_allows_admin():
    state = MockState(user_id="user-123", user_role="administrator")
    assert require_administrator(state) == "user-123"


def test_require_administrator_denies_supervisor():
    state = MockState(user_id="user-123", user_role="supervisor")
    with pytest.raises(InsufficientPermissionError):
        require_administrator(state)
