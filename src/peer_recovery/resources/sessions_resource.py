"""MCP resource: sessions://session_id — Read-only recovery session information."""


async def get_sessions_resource(
    uri: str,
    session_factory,
    audit_logger,
) -> dict:
    """
    Get recovery session resource by URI pattern.

    URI format: sessions://session_id

    Returns: Recovery session details (notes decrypted at DB layer, audit-logged)
    """
    parts = uri.split("://")
    if len(parts) != 2 or parts[0] != "sessions":
        raise ValueError(f"Invalid session resource URI: {uri}")

    session_id = parts[1]

    async with session_factory() as db_session:
        from peer_recovery.db.models.session import RecoverySession

        record = await db_session.get(RecoverySession, session_id)
        if not record:
            raise ValueError(f"Session {session_id} not found")

        await audit_logger.log_read(
            resource_type="recovery_session",
            resource_id=session_id,
            client_id=record.client_id,
        )

        return {
            "id": record.id,
            "client_id": record.client_id,
            "peer_id": record.peer_id,
            "session_type": record.session_type,
            "soap_note": record.soap_note,
            "billing_code": record.billing_code,
            "risk_score": record.risk_score,
            "session_timestamp": record.session_timestamp.isoformat(),
        }
