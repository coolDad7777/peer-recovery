"""MCP tool: voice_to_notes — Convert audio to SOAP notes with billing."""
from typing import Optional
from dataclasses import asdict

from peer_recovery.auth.dependencies import require_auth
from peer_recovery.compliance.consent import assert_consent, ConsentError
from peer_recovery.db.models.session import RecoverySession


async def voice_to_notes(
    request_state,
    session_factory,
    audit_logger,
    ai_registry,
    audio_path: str,
    session_id: str,
    client_id: str,
    session_type: str = "check-in",
    duration_minutes: int = 30,
) -> dict:
    """
    Convert audio to SOAP notes with billing code.

    Requires:
    - Authentication
    - Valid consent for client access
    - Valid session record

    Args:
        request_state: Request state with user_id
        session_factory: Database session factory
        audit_logger: Audit logger
        ai_registry: AI provider registry
        audio_path: Path to audio file
        session_id: Recovery session ID
        client_id: Client ID
        session_type: Type of session
        duration_minutes: Session duration

    Returns:
        Dict with notes, soap_note, billing_code, risk_score, session_id
    """
    # Require authentication
    user_id = require_auth(request_state)

    # Get database session
    async with session_factory() as session:
        # Check consent (42 CFR Part 2)
        try:
            await assert_consent(session, client_id, "access", user_id)
        except ConsentError as e:
            # Audit failed consent check
            await audit_logger.log_consent_check(
                client_id=client_id,
                actor_id=user_id,
                outcome="failure",
                detail={"reason": str(e)},
            )
            raise ValueError(f"Consent check failed: {e}")

        # Get session record
        recovery_session = await session.get(RecoverySession, session_id)
        if not recovery_session:
            raise ValueError(f"Session {session_id} not found")

        # Verify session belongs to client
        if recovery_session.client_id != client_id:
            raise ValueError("Session does not belong to specified client")

        # Mock audio processing: in production, would transcribe audio
        transcript = f"[Mock transcript from {audio_path}]"

        # Generate SOAP note
        soap_note_obj = await ai_registry.soap_generator.generate(
            transcript=transcript,
            session_type=session_type,
        )

        # Get billing code
        billing_code = await ai_registry.billing_suggester.suggest(
            session_type=session_type,
            duration_minutes=duration_minutes,
        )

        # Analyze sentiment for risk score
        sentiment_result = await ai_registry.sentiment_analyzer.analyze(transcript)
        risk_score = sentiment_result.risk_score

        # Update session record
        recovery_session.soap_note = soap_note_obj.assessment
        recovery_session.billing_code = billing_code
        recovery_session.risk_score = risk_score
        recovery_session.audio_path = audio_path
        recovery_session.notes = transcript
        await session.commit()

        # Audit logging
        await audit_logger.log_create(
            resource_type="recovery_session",
            resource_id=session_id,
            client_id=client_id,
            actor_id=user_id,
            actor_role=request_state.user_role,
            detail={
                "session_type": session_type,
                "billing_code": billing_code,
                "risk_score": risk_score,
            },
        )

        return {
            "notes": transcript,
            "soap_note": {
                "subjective": soap_note_obj.subjective,
                "objective": soap_note_obj.objective,
                "assessment": soap_note_obj.assessment,
                "plan": soap_note_obj.plan,
            },
            "billing_code": billing_code,
            "risk_score": risk_score,
            "session_id": session_id,
        }
