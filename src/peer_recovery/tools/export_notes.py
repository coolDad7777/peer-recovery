"""MCP tool: export_notes — Export session notes in multiple formats."""
from datetime import datetime, timedelta
from typing import Optional
import json

from peer_recovery.auth.dependencies import require_supervisor
from peer_recovery.compliance.consent import assert_consent, ConsentError
from peer_recovery.db.repositories.session_repo import SessionRepository


async def export_notes(
    request_state,
    session_factory,
    audit_logger,
    client_id: str,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    format: str = "json",
) -> dict:
    """
    Export session notes in multiple formats (PDF, DOCX, JSON).

    Requires supervisor or administrator role.

    Args:
        request_state: Request state with user_id
        session_factory: Database session factory
        audit_logger: Audit logger
        client_id: Client ID
        date_from: Start date for export range
        date_to: End date for export range
        format: Export format (json, pdf, docx)

    Returns:
        Dict with export data and metadata
    """
    # Require supervisor role
    user_id = require_supervisor(request_state)

    if date_from is None:
        date_from = datetime.utcnow() - timedelta(days=90)
    if date_to is None:
        date_to = datetime.utcnow()

    async with session_factory() as session:
        # Check consent for export
        try:
            await assert_consent(session, client_id, "export", user_id)
        except ConsentError as e:
            await audit_logger.log_consent_check(
                client_id=client_id,
                actor_id=user_id,
                outcome="failure",
            )
            raise ValueError(f"Export consent required: {e}")

        # Get sessions in date range
        session_repo = SessionRepository(session)
        all_sessions = await session_repo.get_by_client(client_id)

        # Filter by date range
        filtered = [
            s for s in all_sessions
            if date_from <= s.session_timestamp <= date_to
        ]

        # Build export data
        export_data = {
            "client_id": client_id,
            "export_date": datetime.utcnow().isoformat(),
            "date_range": {
                "from": date_from.isoformat(),
                "to": date_to.isoformat(),
            },
            "session_count": len(filtered),
            "sessions": [
                {
                    "id": s.id,
                    "date": s.session_timestamp.isoformat(),
                    "type": s.session_type,
                    "notes": s.notes,
                    "soap_note": s.soap_note,
                    "billing_code": s.billing_code,
                    "risk_score": s.risk_score,
                }
                for s in filtered
            ],
        }

        # Format output
        if format.lower() == "json":
            output = json.dumps(export_data, indent=2, default=str)
            content_type = "application/json"
            filename = f"client_{client_id}_sessions.json"

        elif format.lower() == "pdf":
            # Mock PDF generation
            output = f"PDF Export for {client_id}: {len(filtered)} sessions"
            content_type = "application/pdf"
            filename = f"client_{client_id}_sessions.pdf"

        elif format.lower() == "docx":
            # Mock DOCX generation
            output = f"DOCX Export for {client_id}: {len(filtered)} sessions"
            content_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            filename = f"client_{client_id}_sessions.docx"

        else:
            raise ValueError(f"Unsupported format: {format}")

        # Audit logging
        await audit_logger.log_export(
            resource_type="recovery_sessions",
            client_id=client_id,
            actor_id=user_id,
            actor_role=request_state.user_role,
            detail={
                "format": format,
                "session_count": len(filtered),
                "date_range": {
                    "from": date_from.isoformat(),
                    "to": date_to.isoformat(),
                },
            },
        )

        return {
            "filename": filename,
            "content_type": content_type,
            "data": output,
            "session_count": len(filtered),
            "format": format,
        }
