"""MCP resource: crisis://crisis_id — Read-only crisis log information."""


async def get_crisis_resource(
    uri: str,
    session_factory,
    audit_logger,
) -> dict:
    """
    Get crisis log resource by URI pattern.

    URI format: crisis://crisis_id

    Returns: Crisis log details including risk score, level, and escalation status.
    """
    parts = uri.split("://")
    if len(parts) != 2 or parts[0] != "crisis":
        raise ValueError(f"Invalid crisis resource URI: {uri}")

    crisis_id = parts[1]

    async with session_factory() as db_session:
        from peer_recovery.db.models.crisis import CrisisLog

        record = await db_session.get(CrisisLog, crisis_id)
        if not record:
            raise ValueError(f"Crisis log {crisis_id} not found")

        await audit_logger.log_read(
            resource_type="crisis_log",
            resource_id=crisis_id,
            client_id=record.client_id,
        )

        return {
            "id": record.id,
            "client_id": record.client_id,
            "peer_id": record.peer_id,
            "risk_score": record.risk_score,
            "risk_level": record.risk_level.value,
            "escalation_needed": record.escalation_needed,
            "escalated_to": record.escalated_to,
            "escalated_at": record.escalated_at.isoformat() if record.escalated_at else None,
            "resolved_at": record.resolved_at.isoformat() if record.resolved_at else None,
            "contact_timestamp": record.contact_timestamp.isoformat(),
        }
