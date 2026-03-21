"""MCP resource: clients://client_id — Read-only client information."""


async def get_clients_resource(
    uri: str,
    session_factory,
    audit_logger,
) -> dict:
    """
    Get client resource by URI pattern.

    URI format: clients://client_id

    Returns: Client information (PII encrypted at DB layer)
    """
    # Parse URI: clients://client_id
    parts = uri.split("://")
    if len(parts) != 2 or parts[0] != "clients":
        raise ValueError(f"Invalid client resource URI: {uri}")

    client_id = parts[1]

    async with session_factory() as session:
        from peer_recovery.db.models.client import Client

        client = await session.get(Client, client_id)
        if not client:
            raise ValueError(f"Client {client_id} not found")

        # Audit logging
        await audit_logger.log_read(
            resource_type="client",
            resource_id=client_id,
            client_id=client_id,
        )

        return {
            "id": client.id,
            "name": client.name,
            "date_of_birth": client.date_of_birth.isoformat() if client.date_of_birth else None,
            "recovery_start": client.recovery_start.isoformat() if client.recovery_start else None,
            "risk_level": client.risk_level,
            "last_contact": client.last_contact.isoformat() if client.last_contact else None,
            "assigned_peer_id": client.assigned_peer_id,
            "is_active": client.is_active,
        }
