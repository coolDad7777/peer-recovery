"""MCP tool: crisis_triage — Risk assessment and escalation."""
from datetime import datetime, timedelta
from typing import Optional

from peer_recovery.auth.dependencies import require_auth
from peer_recovery.db.models.crisis import CrisisLog
from peer_recovery.db.repositories.session_repo import SessionRepository


async def crisis_triage(
    request_state,
    session_factory,
    audit_logger,
    ai_registry,
    client_id: str,
    contact_text: str,
    peer_id: str,
    timestamp: Optional[datetime] = None,
) -> dict:
    """
    Assess crisis risk and determine escalation.

    Risk scoring:
    - Base: sentiment analysis (1-10)
    - +2 if suicidal/want to die
    - +1 if last check-in > 72h ago
    - +1 if declining trend
    - -1 if recovery_days > 30
    - Final: clamp(1-10)
    - Escalate if >= 7

    Args:
        request_state: Request state with user_id
        session_factory: Database session factory
        audit_logger: Audit logger
        ai_registry: AI provider registry
        client_id: Client ID
        contact_text: Client contact/crisis message
        peer_id: Peer specialist ID
        timestamp: Contact timestamp (default now)

    Returns:
        Dict with risk_level, action, escalation_needed, crisis_log_id
    """
    if timestamp is None:
        timestamp = datetime.utcnow()

    user_id = require_auth(request_state)

    async with session_factory() as session:
        # Analyze sentiment
        sentiment_result = await ai_registry.sentiment_analyzer.analyze(contact_text)
        risk_score = sentiment_result.risk_score

        # Apply modifiers
        if "suicidal" in sentiment_result.flags or "want to die" in contact_text.lower():
            risk_score += 2

        # Check last contact
        session_repo = SessionRepository(session)
        recent_sessions = await session_repo.get_recent_sessions(client_id, hours=72)
        if not recent_sessions:
            risk_score += 1

        # Check for declining trend (would require historical data in production)
        # For mock: skip this
        # risk_score += 1  # if declining

        # Check recovery days (would require client model in production)
        # risk_score -= 1  # if recovery_days > 30

        # Clamp to 1-10
        risk_score = max(1, min(10, risk_score))

        # Determine risk level
        if risk_score >= 8:
            risk_level = "critical"
        elif risk_score >= 6:
            risk_level = "high"
        elif risk_score >= 4:
            risk_level = "medium"
        else:
            risk_level = "low"

        # Determine escalation
        escalation_needed = risk_score >= 7

        # Determine action
        if risk_level == "critical":
            action = "Immediate supervisor notification and safety planning required"
        elif risk_level == "high":
            action = "Escalate to supervisor for assessment and intervention planning"
        elif risk_level == "medium":
            action = "Increase monitoring frequency; review coping strategies"
        else:
            action = "Continue routine monitoring and support"

        # Create crisis log
        crisis_log = CrisisLog(
            client_id=client_id,
            peer_id=peer_id,
            contact_text=contact_text,
            risk_score=risk_score,
            risk_level=risk_level,
            action_taken=action,
            escalation_needed=escalation_needed,
            contact_timestamp=timestamp,
        )

        session.add(crisis_log)
        await session.commit()
        await session.refresh(crisis_log)

        # Audit logging
        await audit_logger.log_create(
            resource_type="crisis_log",
            resource_id=crisis_log.id,
            client_id=client_id,
            actor_id=user_id,
            actor_role=request_state.user_role,
            detail={
                "risk_score": risk_score,
                "risk_level": risk_level,
                "escalation_needed": escalation_needed,
                "flags": sentiment_result.flags,
            },
        )

        return {
            "risk_level": risk_level,
            "risk_score": risk_score,
            "action": action,
            "escalation_needed": escalation_needed,
            "crisis_log_id": crisis_log.id,
            "escalated_to": crisis_log.escalated_to,
            "flags": sentiment_result.flags,
        }
