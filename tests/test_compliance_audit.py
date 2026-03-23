"""Tests for HIPAA audit logging."""
import pytest

from peer_recovery.compliance.audit_logger import AuditLogger
from peer_recovery.db.models.audit import AuditLog, AuditActionEnum


@pytest.mark.asyncio
async def test_log_event_creates_db_record(audit_logger):
    record = await audit_logger.log_event(
        action=AuditActionEnum.READ,
        resource_type="client",
        actor_id="user-123",
        actor_role="peer",
        resource_id="client-456",
    )
    assert record.id is not None
    assert record.action == AuditActionEnum.READ.value
    assert record.resource_type == "client"
    assert record.actor_id == "user-123"
    assert record.resource_id == "client-456"
    assert record.outcome == "success"


@pytest.mark.asyncio
async def test_log_event_failure_outcome(audit_logger):
    record = await audit_logger.log_event(
        action=AuditActionEnum.LOGIN,
        resource_type="auth",
        actor_id="user-123",
        actor_role="peer",
        outcome="failure",
    )
    assert record.outcome == "failure"


@pytest.mark.asyncio
async def test_log_event_with_session_token_hash(audit_logger):
    record = await audit_logger.log_event(
        action=AuditActionEnum.READ,
        resource_type="client",
        session_token="my-secret-token",
    )
    assert record.session_token_hash is not None
    assert record.session_token_hash != "my-secret-token"
    assert len(record.session_token_hash) == 64  # SHA-256 hex


@pytest.mark.asyncio
async def test_log_read(audit_logger):
    record = await audit_logger.log_read(
        resource_type="client",
        resource_id="client-1",
        client_id="client-1",
        actor_id="user-1",
    )
    assert record.action == AuditActionEnum.READ.value


@pytest.mark.asyncio
async def test_log_create(audit_logger):
    record = await audit_logger.log_create(
        resource_type="session",
        resource_id="session-1",
        actor_id="user-1",
    )
    assert record.action == AuditActionEnum.CREATE.value


@pytest.mark.asyncio
async def test_log_consent_check(audit_logger):
    record = await audit_logger.log_consent_check(
        client_id="client-1",
        actor_id="user-1",
    )
    assert record.action == AuditActionEnum.CONSENT_CHECK.value
    assert record.resource_type == "consent"
    assert record.outcome == "success"


@pytest.mark.asyncio
async def test_log_consent_check_failure(audit_logger):
    record = await audit_logger.log_consent_check(
        client_id="client-1",
        outcome="failure",
    )
    assert record.outcome == "failure"


@pytest.mark.asyncio
async def test_log_export(audit_logger):
    record = await audit_logger.log_export(
        resource_type="notes",
        client_id="client-1",
        actor_id="user-1",
    )
    assert record.action == AuditActionEnum.EXPORT.value
    assert record.client_id == "client-1"


@pytest.mark.asyncio
async def test_log_login_success(audit_logger):
    record = await audit_logger.log_login(
        actor_id="user-1",
        actor_role="peer",
        ip_address="127.0.0.1",
        user_agent="TestAgent/1.0",
    )
    assert record.action == AuditActionEnum.LOGIN.value
    assert record.actor_id == "user-1"
    assert record.actor_role == "peer"
    assert record.ip_address == "127.0.0.1"
    assert record.outcome == "success"


@pytest.mark.asyncio
async def test_log_login_failure(audit_logger):
    record = await audit_logger.log_login(
        actor_id="baduser",
        actor_role="unknown",
        outcome="failure",
    )
    assert record.outcome == "failure"


@pytest.mark.asyncio
async def test_log_event_with_detail(audit_logger):
    detail = {"reason": "test", "count": 5}
    record = await audit_logger.log_event(
        action="UPDATE",
        resource_type="user",
        detail=detail,
    )
    assert record.detail == detail


@pytest.mark.asyncio
async def test_log_event_string_action(audit_logger):
    record = await audit_logger.log_event(
        action="CUSTOM_ACTION",
        resource_type="custom",
    )
    assert record.action == "CUSTOM_ACTION"
