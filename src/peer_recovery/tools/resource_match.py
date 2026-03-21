"""MCP tool: resource_match — Match client needs to resources."""
from typing import Optional, List

from sqlalchemy import select

from peer_recovery.auth.dependencies import require_auth
from peer_recovery.compliance.consent import assert_consent, ConsentError
from peer_recovery.db.models.client import Client


async def resource_match(
    request_state,
    session_factory,
    audit_logger,
    ai_registry,
    client_id: str,
    client_needs: Optional[List[str]] = None,
    location: Optional[str] = None,
) -> dict:
    """
    Match client needs to available resources.

    Args:
        request_state: Request state with user_id
        session_factory: Database session factory
        audit_logger: Audit logger
        ai_registry: AI provider registry
        client_id: Client ID
        client_needs: List of client needs (if None, uses defaults)
        location: Location for resource search

    Returns:
        Dict with resources list and predicted barriers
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

        # Get client for location info
        client = await session.get(Client, client_id)
        if not client:
            raise ValueError(f"Client {client_id} not found")

        if location is None:
            location = "local"

        if client_needs is None:
            client_needs = ["mental_health", "substance_abuse_treatment"]

        # Mock resource directory
        # In production, would query from resource_directory table
        mock_resources = [
            {
                "id": "res-1",
                "name": "County Mental Health Center",
                "resource_type": "mental_health",
                "location": "123 Health St",
                "zipcode": "12345",
                "phone": "555-0100",
                "availability": "Mon-Fri 9-5",
                "accepts_medicaid": True,
                "requires_id": False,
                "is_active": True,
            },
            {
                "id": "res-2",
                "name": "Recovery House Outpatient",
                "resource_type": "substance_abuse",
                "location": "456 Recovery Rd",
                "zipcode": "12346",
                "phone": "555-0200",
                "availability": "7 days/week",
                "accepts_medicaid": True,
                "requires_id": True,
                "is_active": True,
            },
            {
                "id": "res-3",
                "name": "Community Food Bank",
                "resource_type": "food_bank",
                "location": "789 Support Ave",
                "zipcode": "12345",
                "phone": "555-0300",
                "availability": "Wed, Sat 10-2",
                "accepts_medicaid": False,
                "requires_id": True,
                "is_active": True,
            },
        ]

        # Match resources
        matched = await ai_registry.resource_matcher.match(
            client_needs=client_needs,
            location=location,
            resources=mock_resources,
        )

        # Predict barriers
        barriers = []
        if any(r.requires_id for r in matched):
            barriers.append("requires_valid_id")
        if not all(r.accepts_medicaid for r in matched):
            barriers.append("limited_medicaid_providers")
        if any("limited" in r.availability.lower() for r in matched):
            barriers.append("limited_hours")

        # Audit logging
        await audit_logger.log_read(
            resource_type="resources",
            client_id=client_id,
            actor_id=user_id,
            actor_role=request_state.user_role,
            detail={
                "needs_requested": client_needs,
                "matches_found": len(matched),
            },
        )

        return {
            "resources": [
                {
                    "name": r.name,
                    "type": r.resource_type,
                    "contact": r.phone,
                    "location": r.location,
                    "availability": r.availability,
                    "match_score": r.match_score,
                }
                for r in matched
            ],
            "barriers_predicted": barriers,
            "total_matches": len(matched),
        }
