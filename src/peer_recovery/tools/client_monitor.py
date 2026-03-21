"""MCP tool: client_monitor — Track progress and milestones."""
from datetime import datetime, timedelta
from typing import Optional

from peer_recovery.auth.dependencies import require_auth
from peer_recovery.compliance.consent import assert_consent, ConsentError
from peer_recovery.db.repositories.session_repo import SessionRepository
from peer_recovery.db.repositories.crisis_repo import CrisisRepository


async def client_monitor(
    request_state,
    session_factory,
    audit_logger,
    client_id: str,
    last_check_in: Optional[datetime] = None,
) -> dict:
    """
    Monitor client progress and identify risk flags.

    Args:
        request_state: Request state with user_id
        session_factory: Database session factory
        audit_logger: Audit logger
        client_id: Client ID
        last_check_in: Optional timestamp of last check-in

    Returns:
        Dict with trend, risk_flags, milestones, days_in_recovery
    """
    user_id = require_auth(request_state)

    async with session_factory() as session:
        # Check consent
        try:
            await assert_consent(session, client_id, "access", user_id)
        except ConsentError as e:
            await audit_logger.log_consent_check(
                client_id=client_id,
                actor_id=user_id,
                outcome="failure",
            )
            raise ValueError(f"Consent check failed: {e}")

        # Get recent sessions
        session_repo = SessionRepository(session)
        recent_sessions = await session_repo.get_recent_sessions(client_id, hours=168)  # 1 week

        # Get recent crisis logs
        crisis_repo = CrisisRepository(session)
        recent_crises = await crisis_repo.get_recent_for_client(client_id, hours=168)

        # Determine trend
        if not recent_sessions and not recent_crises:
            trend = "no_recent_activity"
        elif recent_crises and any(c.risk_level == "critical" for c in recent_crises):
            trend = "declining"
        elif recent_sessions and sum(1 for s in recent_sessions if s.risk_score >= 7) > len(recent_sessions) / 2:
            trend = "declining"
        elif recent_sessions:
            avg_risk = sum(s.risk_score for s in recent_sessions) / len(recent_sessions)
            if avg_risk < 4:
                trend = "improving"
            else:
                trend = "stable"
        else:
            trend = "stable"

        # Collect risk flags
        risk_flags = []
        if not recent_sessions and last_check_in:
            hours_since_contact = (datetime.utcnow() - last_check_in).total_seconds() / 3600
            if hours_since_contact > 72:
                risk_flags.append("no_contact_72h")

        if recent_crises:
            risk_flags.append(f"recent_crises_{len(recent_crises)}")

        high_risk_sessions = [s for s in recent_sessions if s.risk_score >= 7]
        if high_risk_sessions:
            risk_flags.append(f"high_risk_sessions_{len(high_risk_sessions)}")

        # Calculate milestones (simplified)
        milestones = []
        if len(recent_sessions) >= 5:
            milestones.append("5_sessions_completed")
        if len(recent_sessions) >= 10:
            milestones.append("10_sessions_completed")
        if not [c for c in recent_crises if c.risk_level == "critical"]:
            milestones.append("no_critical_crises_this_week")

        # Get recovery start (would query from Client model in production)
        # For mock: assume started 30 days ago
        days_in_recovery = 30

        # Audit logging
        await audit_logger.log_read(
            resource_type="client",
            resource_id=client_id,
            client_id=client_id,
            actor_id=user_id,
            actor_role=request_state.user_role,
        )

        return {
            "trend": trend,
            "risk_flags": risk_flags,
            "milestones": milestones,
            "days_in_recovery": days_in_recovery,
            "last_risk_score": recent_sessions[0].risk_score if recent_sessions else None,
            "session_count_week": len(recent_sessions),
            "crisis_count_week": len(recent_crises),
        }
