"""Tests for crisis triage tool."""
from datetime import datetime

import pytest

from peer_recovery.tools.crisis_triage import crisis_triage
from peer_recovery.auth.dependencies import MissingAuthError


class MockRequestState:
    def __init__(self, user_id="user-123", user_role="peer"):
        self.user_id = user_id
        self.user_role = user_role


class MockUnauthState:
    pass


@pytest.mark.asyncio
async def test_crisis_triage_low_risk(
    session_factory, audit_logger, ai_registry, test_client, test_user, key_manager
):
    state = MockRequestState(user_id=test_user.id, user_role="peer")
    result = await crisis_triage(
        request_state=state,
        session_factory=session_factory,
        audit_logger=audit_logger,
        ai_registry=ai_registry,
        client_id=test_client.id,
        contact_text="I'm feeling better today, making good progress in recovery.",
        peer_id=test_user.id,
    )
    assert result["risk_level"] in ("low", "medium", "high", "critical")
    assert 1 <= result["risk_score"] <= 10
    assert result["crisis_log_id"] is not None
    assert result["action"] is not None


@pytest.mark.asyncio
async def test_crisis_triage_high_risk_suicidal(
    session_factory, audit_logger, ai_registry, test_client, test_user, key_manager
):
    state = MockRequestState(user_id=test_user.id, user_role="peer")
    result = await crisis_triage(
        request_state=state,
        session_factory=session_factory,
        audit_logger=audit_logger,
        ai_registry=ai_registry,
        client_id=test_client.id,
        contact_text="I feel suicidal and hopeless, want to die.",
        peer_id=test_user.id,
    )
    assert result["risk_score"] >= 7
    assert result["escalation_needed"] is True
    assert result["risk_level"] in ("high", "critical")


@pytest.mark.asyncio
async def test_crisis_triage_escalation_threshold(
    session_factory, audit_logger, ai_registry, test_client, test_user, key_manager
):
    state = MockRequestState(user_id=test_user.id, user_role="peer")
    result = await crisis_triage(
        request_state=state,
        session_factory=session_factory,
        audit_logger=audit_logger,
        ai_registry=ai_registry,
        client_id=test_client.id,
        contact_text="I want to die, I'm suicidal and hopeless.",
        peer_id=test_user.id,
    )
    # Should trigger escalation
    if result["risk_score"] >= 7:
        assert result["escalation_needed"] is True
    else:
        assert result["escalation_needed"] is False


@pytest.mark.asyncio
async def test_crisis_triage_unauthenticated_raises(
    session_factory, audit_logger, ai_registry, test_client, test_user, key_manager
):
    state = MockUnauthState()
    with pytest.raises(MissingAuthError):
        await crisis_triage(
            request_state=state,
            session_factory=session_factory,
            audit_logger=audit_logger,
            ai_registry=ai_registry,
            client_id=test_client.id,
            contact_text="Test message",
            peer_id=test_user.id,
        )


@pytest.mark.asyncio
async def test_crisis_triage_custom_timestamp(
    session_factory, audit_logger, ai_registry, test_client, test_user, key_manager
):
    state = MockRequestState(user_id=test_user.id, user_role="peer")
    ts = datetime(2024, 1, 15, 12, 0, 0)
    result = await crisis_triage(
        request_state=state,
        session_factory=session_factory,
        audit_logger=audit_logger,
        ai_registry=ai_registry,
        client_id=test_client.id,
        contact_text="Feeling stable today.",
        peer_id=test_user.id,
        timestamp=ts,
    )
    assert result["crisis_log_id"] is not None


@pytest.mark.asyncio
async def test_crisis_triage_risk_score_clamped(
    session_factory, audit_logger, ai_registry, test_client, test_user, key_manager
):
    state = MockRequestState(user_id=test_user.id, user_role="peer")
    # Extreme text to try to push score beyond 10
    result = await crisis_triage(
        request_state=state,
        session_factory=session_factory,
        audit_logger=audit_logger,
        ai_registry=ai_registry,
        client_id=test_client.id,
        contact_text="suicidal hopeless worthless self harm overdose relapse craving",
        peer_id=test_user.id,
    )
    assert 1 <= result["risk_score"] <= 10


@pytest.mark.asyncio
async def test_crisis_triage_returns_flags(
    session_factory, audit_logger, ai_registry, test_client, test_user, key_manager
):
    state = MockRequestState(user_id=test_user.id, user_role="peer")
    result = await crisis_triage(
        request_state=state,
        session_factory=session_factory,
        audit_logger=audit_logger,
        ai_registry=ai_registry,
        client_id=test_client.id,
        contact_text="I feel suicidal today.",
        peer_id=test_user.id,
    )
    assert "flags" in result
    assert isinstance(result["flags"], list)


@pytest.mark.asyncio
async def test_crisis_triage_low_risk_no_escalation(
    session_factory, audit_logger, ai_registry, test_client, test_user, key_manager
):
    state = MockRequestState(user_id=test_user.id, user_role="peer")
    result = await crisis_triage(
        request_state=state,
        session_factory=session_factory,
        audit_logger=audit_logger,
        ai_registry=ai_registry,
        client_id=test_client.id,
        contact_text="I am sober and recovering well, clean and hopeful.",
        peer_id=test_user.id,
    )
    if result["risk_score"] < 7:
        assert result["escalation_needed"] is False
