"""Tests for compliance: consent enforcement and audit logging."""
from datetime import datetime, timedelta
from typing import AsyncGenerator
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from peer_recovery.compliance.consent import (
    assert_consent,
    get_active_consent,
    revoke_consent,
    create_consent,
    ConsentError,
)
from peer_recovery.compliance.audit_logger import AuditLogger
from peer_recovery.db.models.audit import AuditActionEnum


# ---------------------------------------------------------------------------
# Consent tests
# ---------------------------------------------------------------------------

class TestAssertConsent:
    @pytest.mark.asyncio
    async def test_valid_consent_passes(self, session: AsyncSession, test_consent, test_client):
        """assert_consent returns the consent record when valid."""
        result = await assert_consent(session, str(test_client.id), "access")
        assert result is not None
        assert str(result.client_id) == str(test_client.id)

    @pytest.mark.asyncio
    async def test_missing_consent_raises_consent_error(self, session: AsyncSession, test_client):
        """assert_consent raises ConsentError when no consent exists."""
        with pytest.raises(ConsentError, match="No valid consent"):
            await assert_consent(session, str(test_client.id), "billing")

    @pytest.mark.asyncio
    async def test_no_consent_at_all_raises(self, session: AsyncSession):
        """assert_consent raises when client ID doesn't exist."""
        with pytest.raises(ConsentError):
            await assert_consent(session, "00000000-0000-0000-0000-000000000000", "access")

    @pytest.mark.asyncio
    async def test_expired_consent_raises(self, session: AsyncSession, test_client, test_user):
        """Expired consent (valid_until in the past) should not be accepted."""
        from peer_recovery.db.models.client import ConsentRecord
        past = datetime.utcnow() - timedelta(days=1)
        expired = ConsentRecord(
            client_id=test_client.id,
            consented_to="billing",
            consented_by=test_user.id,
            consent_given=past - timedelta(days=10),
            consent_method="digital",
            valid_from=past - timedelta(days=10),
            valid_until=past,
        )
        session.add(expired)
        await session.commit()

        with pytest.raises(ConsentError):
            await assert_consent(session, str(test_client.id), "billing")

    @pytest.mark.asyncio
    async def test_revoked_consent_raises(self, session: AsyncSession, test_client, test_consent):
        """Revoked consent should not be accepted."""
        test_consent.revoked_at = datetime.utcnow() - timedelta(hours=1)
        await session.commit()

        with pytest.raises(ConsentError):
            await assert_consent(session, str(test_client.id), "access")


class TestGetActiveConsent:
    @pytest.mark.asyncio
    async def test_returns_consent_when_valid(self, session: AsyncSession, test_consent, test_client):
        result = await get_active_consent(session, str(test_client.id), "access")
        assert result is not None

    @pytest.mark.asyncio
    async def test_returns_none_when_no_consent(self, session: AsyncSession, test_client):
        result = await get_active_consent(session, str(test_client.id), "billing")
        assert result is None


class TestRevokeConsent:
    @pytest.mark.asyncio
    async def test_revoke_sets_revoked_at(self, session: AsyncSession, test_consent, test_client):
        count = await revoke_consent(session, str(test_client.id), "access")
        assert count == 1
        await session.refresh(test_consent)
        assert test_consent.revoked_at is not None

    @pytest.mark.asyncio
    async def test_revoke_non_existent_returns_zero(self, session: AsyncSession, test_client):
        count = await revoke_consent(session, str(test_client.id), "export")
        assert count == 0

    @pytest.mark.asyncio
    async def test_revoked_consent_no_longer_valid(self, session: AsyncSession, test_consent, test_client):
        await revoke_consent(session, str(test_client.id), "access")
        with pytest.raises(ConsentError):
            await assert_consent(session, str(test_client.id), "access")


class TestCreateConsent:
    @pytest.mark.asyncio
    async def test_create_consent_record(self, session: AsyncSession, test_client, test_user):
        consent = await create_consent(
            session=session,
            client_id=str(test_client.id),
            consent_type="billing",
            consented_by=str(test_user.id),
            consent_method="written",
        )
        assert consent.id is not None
        assert consent.consented_to == "billing"
        assert consent.revoked_at is None

    @pytest.mark.asyncio
    async def test_created_consent_is_valid(self, session: AsyncSession, test_client, test_user):
        await create_consent(
            session=session,
            client_id=str(test_client.id),
            consent_type="research",
            consented_by=str(test_user.id),
        )
        result = await assert_consent(session, str(test_client.id), "research")
        assert result is not None

    @pytest.mark.asyncio
    async def test_create_consent_with_expiry(self, session: AsyncSession, test_client, test_user):
        expires = datetime.utcnow() + timedelta(days=30)
        consent = await create_consent(
            session=session,
            client_id=str(test_client.id),
            consent_type="export",
            consented_by=str(test_user.id),
            valid_until=expires,
        )
        assert consent.valid_until is not None


# ---------------------------------------------------------------------------
# AuditLogger tests
# ---------------------------------------------------------------------------

class TestAuditLogger:
    @pytest.mark.asyncio
    async def test_log_event_creates_record(self, audit_logger: AuditLogger, test_user):
        log = await audit_logger.log_event(
            action=AuditActionEnum.READ,
            resource_type="client",
            actor_id=str(test_user.id),
            actor_role=test_user.role,
            outcome="success",
        )
        assert log.id is not None
        assert log.action == AuditActionEnum.READ.value

    @pytest.mark.asyncio
    async def test_log_read_helper(self, audit_logger: AuditLogger, test_user):
        log = await audit_logger.log_read(
            resource_type="client",
            resource_id="resource-123",
            actor_id=str(test_user.id),
            actor_role=test_user.role,
        )
        assert log.action == AuditActionEnum.READ.value

    @pytest.mark.asyncio
    async def test_log_create_helper(self, audit_logger: AuditLogger, test_user):
        log = await audit_logger.log_create(
            resource_type="session",
            actor_id=str(test_user.id),
            actor_role=test_user.role,
        )
        assert log.action == AuditActionEnum.CREATE.value

    @pytest.mark.asyncio
    async def test_log_login_records_actor(self, audit_logger: AuditLogger, test_user):
        log = await audit_logger.log_login(
            actor_id=str(test_user.id),
            actor_role=test_user.role,
            outcome="success",
        )
        assert log.action == AuditActionEnum.LOGIN.value
        assert str(log.actor_id) == str(test_user.id)

    @pytest.mark.asyncio
    async def test_log_login_failure(self, audit_logger: AuditLogger):
        log = await audit_logger.log_login(
            actor_id="unknown",
            actor_role="unknown",
            outcome="failure",
            detail={"reason": "invalid_credentials"},
        )
        assert log.outcome == "failure"

    @pytest.mark.asyncio
    async def test_log_export_action(self, audit_logger: AuditLogger, test_user, test_client):
        log = await audit_logger.log_export(
            resource_type="session_notes",
            client_id=str(test_client.id),
            actor_id=str(test_user.id),
            actor_role=test_user.role,
        )
        assert log.action == AuditActionEnum.EXPORT.value

    @pytest.mark.asyncio
    async def test_log_consent_check(self, audit_logger: AuditLogger, test_client):
        log = await audit_logger.log_consent_check(
            client_id=str(test_client.id),
            outcome="success",
        )
        assert log.action == AuditActionEnum.CONSENT_CHECK.value

    @pytest.mark.asyncio
    async def test_session_token_is_hashed(self, audit_logger: AuditLogger, test_user):
        raw_token = "my-secret-session-token"
        log = await audit_logger.log_event(
            action=AuditActionEnum.LOGIN,
            resource_type="auth",
            actor_id=str(test_user.id),
            actor_role=test_user.role,
            session_token=raw_token,
        )
        # Raw token must NOT be stored
        assert raw_token not in (log.session_token_hash or "")
        # Hash should be present
        assert log.session_token_hash is not None
        assert len(log.session_token_hash) == 64  # SHA-256 hex digest

    @pytest.mark.asyncio
    async def test_detail_json_stored(self, audit_logger: AuditLogger, test_user):
        detail = {"key": "value", "count": 42}
        log = await audit_logger.log_event(
            action=AuditActionEnum.READ,
            resource_type="client",
            actor_id=str(test_user.id),
            actor_role=test_user.role,
            detail=detail,
        )
        assert log.detail == detail
