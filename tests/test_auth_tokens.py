"""Tests for JWT token management."""
from datetime import timedelta

import pytest

from peer_recovery.auth.tokens import TokenManager
from peer_recovery.config import Settings


@pytest.fixture
def token_manager():
    settings = Settings(
        jwt_secret_key="test-secret-key-that-is-long-enough-32chars",
        jwt_algorithm="HS256",
        jwt_access_token_expire_minutes=15,
        jwt_refresh_token_expire_days=7,
    )
    return TokenManager(settings)


def test_create_access_token_returns_token_and_jti(token_manager):
    token, jti = token_manager.create_access_token(subject="user-123", role="peer")
    assert token
    assert jti
    assert len(jti) > 0


def test_create_access_token_payload(token_manager):
    token, jti = token_manager.create_access_token(subject="user-123", role="peer")
    payload = token_manager.verify_token(token)
    assert payload is not None
    assert payload["sub"] == "user-123"
    assert payload["role"] == "peer"
    assert payload["jti"] == jti
    assert payload["2fa_verified"] is True


def test_create_access_token_totp_not_verified(token_manager):
    token, _ = token_manager.create_access_token(
        subject="user-123", role="peer", totp_verified=False
    )
    payload = token_manager.verify_token(token)
    assert payload["2fa_verified"] is False


def test_create_access_token_custom_expiry(token_manager):
    token, _ = token_manager.create_access_token(
        subject="user-123", role="peer", expires_delta=timedelta(hours=1)
    )
    remaining = token_manager.get_token_expiry_seconds(token)
    assert remaining is not None
    assert 3500 <= remaining <= 3600


def test_create_refresh_token_returns_token_and_jti(token_manager):
    token, jti = token_manager.create_refresh_token(subject="user-123")
    assert token
    assert jti


def test_create_refresh_token_payload(token_manager):
    token, jti = token_manager.create_refresh_token(subject="user-123")
    payload = token_manager.verify_token(token)
    assert payload is not None
    assert payload["sub"] == "user-123"
    assert payload["type"] == "refresh"
    assert payload["jti"] == jti


def test_verify_token_invalid_returns_none(token_manager):
    result = token_manager.verify_token("invalid.token.here")
    assert result is None


def test_verify_token_tampered_returns_none(token_manager):
    token, _ = token_manager.create_access_token(subject="user-123", role="peer")
    tampered = token[:-5] + "XXXXX"
    result = token_manager.verify_token(tampered)
    assert result is None


def test_verify_expired_token_returns_none(token_manager):
    token, _ = token_manager.create_access_token(
        subject="user-123", role="peer", expires_delta=timedelta(seconds=-1)
    )
    result = token_manager.verify_token(token)
    assert result is None


def test_get_token_expiry_seconds(token_manager):
    token, _ = token_manager.create_access_token(
        subject="user-123", role="peer", expires_delta=timedelta(minutes=5)
    )
    remaining = token_manager.get_token_expiry_seconds(token)
    assert remaining is not None
    assert 280 <= remaining <= 300


def test_get_token_expiry_seconds_invalid_token(token_manager):
    result = token_manager.get_token_expiry_seconds("invalid")
    assert result is None


def test_unique_jti_per_token(token_manager):
    _, jti1 = token_manager.create_access_token(subject="user-123", role="peer")
    _, jti2 = token_manager.create_access_token(subject="user-123", role="peer")
    assert jti1 != jti2
