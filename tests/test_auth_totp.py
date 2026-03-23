"""Tests for TOTP two-factor authentication."""
import pytest

from peer_recovery.auth.totp import TOTPManager


@pytest.fixture
def totp_manager():
    return TOTPManager(issuer="TestIssuer")


def test_generate_secret_returns_base32_string(totp_manager):
    secret = totp_manager.generate_secret()
    assert secret
    # Base32 chars
    valid_chars = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ234567=")
    assert all(c in valid_chars for c in secret)


def test_generate_secret_unique(totp_manager):
    s1 = totp_manager.generate_secret()
    s2 = totp_manager.generate_secret()
    assert s1 != s2


def test_get_provisioning_uri_format(totp_manager):
    secret = totp_manager.generate_secret()
    uri = totp_manager.get_provisioning_uri(secret, "testuser")
    assert uri.startswith("otpauth://totp/")
    assert "testuser" in uri
    assert "TestIssuer" in uri


def test_get_provisioning_uri_custom_issuer(totp_manager):
    secret = totp_manager.generate_secret()
    uri = totp_manager.get_provisioning_uri(secret, "user", issuer="CustomIssuer")
    assert "CustomIssuer" in uri


def test_verify_token_valid(totp_manager):
    secret = totp_manager.generate_secret()
    current = totp_manager.get_current_token(secret)
    assert totp_manager.verify_token(secret, current) is True


def test_verify_token_invalid(totp_manager):
    secret = totp_manager.generate_secret()
    assert totp_manager.verify_token(secret, "000000") is False


def test_verify_token_wrong_length(totp_manager):
    secret = totp_manager.generate_secret()
    assert totp_manager.verify_token(secret, "12345") is False


def test_get_current_token_is_6_digits(totp_manager):
    secret = totp_manager.generate_secret()
    token = totp_manager.get_current_token(secret)
    assert len(token) == 6
    assert token.isdigit()
