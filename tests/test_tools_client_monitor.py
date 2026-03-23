"""Tests for client monitor tool."""
from datetime import datetime, timedelta

import pytest

from peer_recovery.tools.client_monitor import client_monitor
from peer_recovery.auth.dependencies import MissingAuthError


class MockRequestState:
    def __init__(self, user_id="user-123", user_role="peer"):
        self.user_id = user_id
        self.user_role = user_role


class MockUnauthState:
    pass


@pytest.mark.asyncio
async def test_client_monitor_returns_expected_keys(
    session_factory, audit_logger, test_client, test_user, test_consent, key_manager
):
    state = MockRequestState(user_id=test_user.id, user_role="peer")
    result = await client_monitor(
        request_state=state,
        session_factory=session_factory,
        audit_logger=audit_logger,
        client_id=test_client.id,
    )
    assert "trend" in result
    assert "risk_flags" in result
    assert "milestones" in result
    assert "days_in_recovery" in result
    assert "session_count_week" in result
    assert "crisis_count_week" in result


@pytest.mark.asyncio
async def test_client_monitor_no_activity_trend(
    session_factory, audit_logger, test_client, test_user, test_consent, key_manager
):
    state = MockRequestState(user_id=test_user.id, user_role="peer")
    result = await client_monitor(
        request_state=state,
        session_factory=session_factory,
        audit_logger=audit_logger,
        client_id=test_client.id,
    )
    # No sessions created, so no_recent_activity
    assert result["trend"] == "no_recent_activity"
    assert result["session_count_week"] == 0
    assert result["crisis_count_week"] == 0


@pytest.mark.asyncio
async def test_client_monitor_consent_required(
    session_factory, audit_logger, test_client, test_user, key_manager
):
    """Test that client with no consent raises ValueError."""
    state = MockRequestState(user_id=test_user.id, user_role="peer")
    # test_client has no consent record (test_consent fixture not included)
    with pytest.raises(ValueError, match="Consent check failed"):
        await client_monitor(
            request_state=state,
            session_factory=session_factory,
            audit_logger=audit_logger,
            client_id=test_client.id,
        )


@pytest.mark.asyncio
async def test_client_monitor_unauthenticated_raises(
    session_factory, audit_logger, test_client, key_manager
):
    state = MockUnauthState()
    with pytest.raises(MissingAuthError):
        await client_monitor(
            request_state=state,
            session_factory=session_factory,
            audit_logger=audit_logger,
            client_id=test_client.id,
        )


@pytest.mark.asyncio
async def test_client_monitor_no_contact_72h_flag(
    session_factory, audit_logger, test_client, test_user, test_consent, key_manager
):
    state = MockRequestState(user_id=test_user.id, user_role="peer")
    old_checkin = datetime.utcnow() - timedelta(hours=80)
    result = await client_monitor(
        request_state=state,
        session_factory=session_factory,
        audit_logger=audit_logger,
        client_id=test_client.id,
        last_check_in=old_checkin,
    )
    assert "no_contact_72h" in result["risk_flags"]


@pytest.mark.asyncio
async def test_client_monitor_recent_checkin_no_flag(
    session_factory, audit_logger, test_client, test_user, test_consent, key_manager
):
    state = MockRequestState(user_id=test_user.id, user_role="peer")
    recent_checkin = datetime.utcnow() - timedelta(hours=24)
    result = await client_monitor(
        request_state=state,
        session_factory=session_factory,
        audit_logger=audit_logger,
        client_id=test_client.id,
        last_check_in=recent_checkin,
    )
    assert "no_contact_72h" not in result["risk_flags"]


@pytest.mark.asyncio
async def test_client_monitor_no_critical_crises_milestone(
    session_factory, audit_logger, test_client, test_user, test_consent, key_manager
):
    state = MockRequestState(user_id=test_user.id, user_role="peer")
    result = await client_monitor(
        request_state=state,
        session_factory=session_factory,
        audit_logger=audit_logger,
        client_id=test_client.id,
    )
    assert "no_critical_crises_this_week" in result["milestones"]
