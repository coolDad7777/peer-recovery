"""Tests for authentication components: tokens, TOTP, RBAC, and dependencies."""
from datetime import timedelta
from unittest.mock import MagicMock

import pytest

from peer_recovery.auth.tokens import TokenManager
from peer_recovery.auth.totp import TOTPManager
from peer_recovery.auth.rbac import Role, PERMISSIONS, has_permission, require_roles
from peer_recovery.auth.dependencies import (
    require_auth,
    require_role,
    require_totp_verified,
    require_supervisor,
    require_administrator,
    MissingAuthError,
    InsufficientPermissionError,
)
from peer_recovery.config import Settings


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_settings(**overrides) -> Settings:
    base = dict(
        database_url="sqlite+aiosqlite:///:memory:",
        redis_url="redis://localhost:6379/1",
        jwt_secret_key="test-secret-key-minimum-32-chars-long",
    )
    base.update(overrides)
    return Settings(**base)


def make_request_state(user_id="user-1", user_role="peer", totp_verified=True):
    state = MagicMock()
    state.user_id = user_id
    state.user_role = user_role
    state.totp_verified = totp_verified
    return state


# ---------------------------------------------------------------------------
# TokenManager
# ---------------------------------------------------------------------------

class TestTokenManager:
    def test_create_access_token_returns_string_and_jti(self):
        tm = TokenManager(make_settings())
        token, jti = tm.create_access_token(subject="user-1", role="peer")
        assert isinstance(token, str)
        assert isinstance(jti, str)
        assert len(jti) > 0

    def test_verify_valid_access_token(self):
        tm = TokenManager(make_settings())
        token, _ = tm.create_access_token(subject="user-42", role="supervisor")
        payload = tm.verify_token(token)
        assert payload is not None
        assert payload["sub"] == "user-42"
        assert payload["role"] == "supervisor"

    def test_verify_token_contains_2fa_flag(self):
        tm = TokenManager(make_settings())
        token, _ = tm.create_access_token(subject="u", role="peer", totp_verified=False)
        payload = tm.verify_token(token)
        assert payload["2fa_verified"] is False

    def test_verify_expired_token_returns_none(self):
        tm = TokenManager(make_settings())
        token, _ = tm.create_access_token(
            subject="u", role="peer", expires_delta=timedelta(seconds=-1)
        )
        assert tm.verify_token(token) is None

    def test_verify_tampered_token_returns_none(self):
        tm = TokenManager(make_settings())
        token, _ = tm.create_access_token(subject="u", role="peer")
        tampered = token[:-4] + "xxxx"
        assert tm.verify_token(tampered) is None

    def test_verify_token_wrong_secret_returns_none(self):
        tm1 = TokenManager(make_settings(jwt_secret_key="secret-a-padded-to-32-char-xxxxx"))
        tm2 = TokenManager(make_settings(jwt_secret_key="secret-b-padded-to-32-char-xxxxx"))
        token, _ = tm1.create_access_token(subject="u", role="peer")
        assert tm2.verify_token(token) is None

    def test_create_refresh_token(self):
        tm = TokenManager(make_settings())
        token, jti = tm.create_refresh_token(subject="user-1")
        payload = tm.verify_token(token)
        assert payload is not None
        assert payload["sub"] == "user-1"
        assert payload["type"] == "refresh"

    def test_get_token_expiry_seconds_positive(self):
        tm = TokenManager(make_settings())
        token, _ = tm.create_access_token(subject="u", role="peer")
        remaining = tm.get_token_expiry_seconds(token)
        assert remaining is not None
        assert remaining > 0

    def test_get_token_expiry_seconds_expired_returns_zero(self):
        tm = TokenManager(make_settings())
        token, _ = tm.create_access_token(
            subject="u", role="peer", expires_delta=timedelta(seconds=-5)
        )
        assert tm.get_token_expiry_seconds(token) is None

    def test_each_token_has_unique_jti(self):
        tm = TokenManager(make_settings())
        _, jti1 = tm.create_access_token(subject="u", role="peer")
        _, jti2 = tm.create_access_token(subject="u", role="peer")
        assert jti1 != jti2


# ---------------------------------------------------------------------------
# TOTPManager
# ---------------------------------------------------------------------------

class TestTOTPManager:
    def test_generate_secret_returns_non_empty_string(self):
        secret = TOTPManager.generate_secret()
        assert isinstance(secret, str)
        assert len(secret) >= 16

    def test_generate_secret_produces_unique_values(self):
        assert TOTPManager.generate_secret() != TOTPManager.generate_secret()

    def test_get_provisioning_uri_contains_issuer(self):
        totp = TOTPManager(issuer="TestApp")
        secret = TOTPManager.generate_secret()
        uri = totp.get_provisioning_uri(secret=secret, username="alice")
        assert "TestApp" in uri
        assert "alice" in uri

    def test_verify_current_token_succeeds(self):
        secret = TOTPManager.generate_secret()
        current = TOTPManager.get_current_token(secret)
        assert TOTPManager.verify_token(secret, current) is True

    def test_verify_wrong_token_fails(self):
        secret = TOTPManager.generate_secret()
        assert TOTPManager.verify_token(secret, "000000") is False

    def test_get_current_token_is_six_digits(self):
        secret = TOTPManager.generate_secret()
        token = TOTPManager.get_current_token(secret)
        assert token.isdigit()
        assert len(token) == 6


# ---------------------------------------------------------------------------
# RBAC
# ---------------------------------------------------------------------------

class TestRBAC:
    def test_peer_can_read_own_clients(self):
        assert has_permission(Role.PEER, "read_own_clients") is True

    def test_peer_cannot_read_all_clients(self):
        assert has_permission(Role.PEER, "read_all_clients") is False

    def test_peer_cannot_export_records(self):
        assert has_permission(Role.PEER, "export_records") is False

    def test_supervisor_can_export_records(self):
        assert has_permission(Role.SUPERVISOR, "export_records") is True

    def test_supervisor_cannot_manage_users(self):
        assert has_permission(Role.SUPERVISOR, "manage_users") is False

    def test_administrator_can_manage_users(self):
        assert has_permission(Role.ADMINISTRATOR, "manage_users") is True

    def test_administrator_can_view_audit_logs(self):
        assert has_permission(Role.ADMINISTRATOR, "view_audit_logs") is True

    def test_unknown_role_string_returns_false(self):
        assert has_permission("hacker", "read_own_clients") is False

    def test_unknown_permission_returns_false(self):
        assert has_permission(Role.ADMINISTRATOR, "fly_a_spaceship") is False

    def test_has_permission_accepts_string_role(self):
        assert has_permission("peer", "read_own_clients") is True

    def test_require_roles_checker_passes(self):
        checker = require_roles(Role.SUPERVISOR, Role.ADMINISTRATOR)
        assert checker(Role.SUPERVISOR) is True
        assert checker(Role.ADMINISTRATOR) is True

    def test_require_roles_checker_fails(self):
        checker = require_roles(Role.SUPERVISOR)
        assert checker(Role.PEER) is False


# ---------------------------------------------------------------------------
# Auth Dependencies
# ---------------------------------------------------------------------------

class TestAuthDependencies:
    def test_require_auth_returns_user_id(self):
        state = make_request_state(user_id="abc-123")
        assert require_auth(state) == "abc-123"

    def test_require_auth_missing_raises(self):
        state = MagicMock(spec=[])  # No attributes
        with pytest.raises(MissingAuthError):
            require_auth(state)

    def test_require_auth_none_user_id_raises(self):
        state = MagicMock()
        state.user_id = None
        with pytest.raises(MissingAuthError):
            require_auth(state)

    def test_require_role_allowed_passes(self):
        state = make_request_state(user_role="supervisor")
        result = require_role(state, "supervisor", "administrator")
        assert result == state.user_id

    def test_require_role_denied_raises(self):
        state = make_request_state(user_role="peer")
        with pytest.raises(InsufficientPermissionError):
            require_role(state, "supervisor")

    def test_require_totp_verified_passes(self):
        state = make_request_state(totp_verified=True)
        assert require_totp_verified(state) == state.user_id

    def test_require_totp_verified_fails_when_false(self):
        state = make_request_state(totp_verified=False)
        with pytest.raises(MissingAuthError, match="Two-factor"):
            require_totp_verified(state)

    def test_require_supervisor_passes_for_supervisor(self):
        state = make_request_state(user_role="supervisor")
        assert require_supervisor(state) == state.user_id

    def test_require_supervisor_passes_for_administrator(self):
        state = make_request_state(user_role="administrator")
        assert require_supervisor(state) == state.user_id

    def test_require_supervisor_fails_for_peer(self):
        state = make_request_state(user_role="peer")
        with pytest.raises(InsufficientPermissionError):
            require_supervisor(state)

    def test_require_administrator_fails_for_supervisor(self):
        state = make_request_state(user_role="supervisor")
        with pytest.raises(InsufficientPermissionError):
            require_administrator(state)
