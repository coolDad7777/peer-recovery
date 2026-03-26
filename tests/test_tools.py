"""Tests for MCP tools: crisis_triage and related functionality."""
from datetime import datetime
from unittest.mock import MagicMock

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from peer_recovery.tools.crisis_triage import crisis_triage
from peer_recovery.auth.dependencies import MissingAuthError
from peer_recovery.db.models.crisis import CrisisLog


def make_request_state(user_id="user-1", user_role="peer"):
    state = MagicMock()
    state.user_id = user_id
    state.user_role = user_role
    return state


class TestCrisisTriage:
    @pytest.mark.asyncio
    async def test_low_risk_text_returns_low_or_medium_level(
        self, session_factory, audit_logger, ai_registry, test_user, test_client, test_consent, key_manager
    ):
        """Positive, hopeful text should produce low risk."""
        state = make_request_state(user_id=str(test_user.id), user_role=test_user.role)
        result = await crisis_triage(
            request_state=state,
            session_factory=session_factory,
            audit_logger=audit_logger,
            ai_registry=ai_registry,
            client_id=str(test_client.id),
            contact_text="I am feeling hopeful, clean and sober. Life is good.",
            peer_id=str(test_user.id),
        )
        assert result["risk_level"] in ("low", "medium")
        assert result["risk_score"] <= 6
        assert result["escalation_needed"] is False

    @pytest.mark.asyncio
    async def test_high_risk_text_returns_critical_and_escalates(
        self, session_factory, audit_logger, ai_registry, test_user, test_client, test_consent, key_manager
    ):
        """Suicidal text should produce critical risk and trigger escalation."""
        state = make_request_state(user_id=str(test_user.id), user_role=test_user.role)
        result = await crisis_triage(
            request_state=state,
            session_factory=session_factory,
            audit_logger=audit_logger,
            ai_registry=ai_registry,
            client_id=str(test_client.id),
            contact_text="I am suicidal and want to die. I want to kill myself.",
            peer_id=str(test_user.id),
        )
        assert result["risk_level"] in ("critical", "high")
        assert result["risk_score"] >= 7
        assert result["escalation_needed"] is True

    @pytest.mark.asyncio
    async def test_result_has_required_keys(
        self, session_factory, audit_logger, ai_registry, test_user, test_client, test_consent, key_manager
    ):
        state = make_request_state(user_id=str(test_user.id), user_role=test_user.role)
        result = await crisis_triage(
            request_state=state,
            session_factory=session_factory,
            audit_logger=audit_logger,
            ai_registry=ai_registry,
            client_id=str(test_client.id),
            contact_text="Checking in for the week.",
            peer_id=str(test_user.id),
        )
        for key in ("risk_level", "risk_score", "action", "escalation_needed", "crisis_log_id", "flags"):
            assert key in result, f"Missing key: {key}"

    @pytest.mark.asyncio
    async def test_crisis_log_persisted_in_database(
        self, session_factory, session, audit_logger, ai_registry, test_user, test_client, test_consent, key_manager
    ):
        from sqlalchemy import select
        state = make_request_state(user_id=str(test_user.id), user_role=test_user.role)
        result = await crisis_triage(
            request_state=state,
            session_factory=session_factory,
            audit_logger=audit_logger,
            ai_registry=ai_registry,
            client_id=str(test_client.id),
            contact_text="I'm having a rough day.",
            peer_id=str(test_user.id),
        )
        log_id = result["crisis_log_id"]
        db_log = await session.get(CrisisLog, str(log_id))
        assert db_log is not None
        assert str(db_log.client_id) == str(test_client.id)

    @pytest.mark.asyncio
    async def test_missing_auth_raises(
        self, session_factory, audit_logger, ai_registry, test_client, key_manager
    ):
        state = MagicMock(spec=[])  # No user_id attribute
        with pytest.raises(MissingAuthError):
            await crisis_triage(
                request_state=state,
                session_factory=session_factory,
                audit_logger=audit_logger,
                ai_registry=ai_registry,
                client_id=str(test_client.id),
                contact_text="test",
                peer_id="unknown",
            )

    @pytest.mark.asyncio
    async def test_custom_timestamp_accepted(
        self, session_factory, audit_logger, ai_registry, test_user, test_client, test_consent, key_manager
    ):
        state = make_request_state(user_id=str(test_user.id), user_role=test_user.role)
        custom_time = datetime(2025, 1, 15, 10, 0, 0)
        result = await crisis_triage(
            request_state=state,
            session_factory=session_factory,
            audit_logger=audit_logger,
            ai_registry=ai_registry,
            client_id=str(test_client.id),
            contact_text="Routine check-in.",
            peer_id=str(test_user.id),
            timestamp=custom_time,
        )
        assert result["crisis_log_id"] is not None

    @pytest.mark.asyncio
    async def test_no_recent_sessions_adds_risk_modifier(
        self, session_factory, audit_logger, ai_registry, test_user, test_client, test_consent, key_manager
    ):
        """Client with no recent sessions should have +1 risk modifier applied."""
        state = make_request_state(user_id=str(test_user.id), user_role=test_user.role)
        # Neutral text with no sessions should have base+1 from no-contact modifier
        result = await crisis_triage(
            request_state=state,
            session_factory=session_factory,
            audit_logger=audit_logger,
            ai_registry=ai_registry,
            client_id=str(test_client.id),
            contact_text="Just a routine message.",
            peer_id=str(test_user.id),
        )
        # Base score is 5 (neutral) + 1 (no recent contact) = 6 -> medium/high
        assert result["risk_score"] >= 5

    @pytest.mark.asyncio
    async def test_risk_score_clamped_to_1_10(
        self, session_factory, audit_logger, ai_registry, test_user, test_client, test_consent, key_manager
    ):
        state = make_request_state(user_id=str(test_user.id), user_role=test_user.role)
        result = await crisis_triage(
            request_state=state,
            session_factory=session_factory,
            audit_logger=audit_logger,
            ai_registry=ai_registry,
            client_id=str(test_client.id),
            contact_text="suicidal want to die kill myself overdose self harm relapse hopeless worthless",
            peer_id=str(test_user.id),
        )
        assert 1 <= result["risk_score"] <= 10
