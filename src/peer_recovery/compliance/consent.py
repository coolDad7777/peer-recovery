"""42 CFR Part 2 consent verification and enforcement."""
from datetime import datetime
from typing import Optional

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from peer_recovery.db.models.client import ConsentRecord


class ConsentError(Exception):
    """Raised when consent requirement is not met."""

    pass


async def assert_consent(
    session: AsyncSession,
    client_id: str,
    consent_type: str,
    actor_id: Optional[str] = None,
) -> ConsentRecord:
    """
    Verify that consent exists for a client access.

    Implements 42 CFR Part 2 consent requirement: every client data access
    must be gated by a valid consent record.

    Args:
        session: Database session
        client_id: Client ID being accessed
        consent_type: Type of consent needed (access, billing, research, export)
        actor_id: Optional actor ID to verify consent was given by specific user

    Returns:
        Valid ConsentRecord

    Raises:
        ConsentError: If no valid consent found
    """
    now = datetime.utcnow()

    # Find valid consent records
    query = select(ConsentRecord).where(
        and_(
            ConsentRecord.client_id == client_id,
            ConsentRecord.consented_to == consent_type,
            ConsentRecord.valid_from <= now,
            (ConsentRecord.valid_until.is_(None) | (ConsentRecord.valid_until >= now)),
            ConsentRecord.revoked_at.is_(None),
        )
    )

    result = await session.execute(query)
    consent = result.scalars().first()

    if not consent:
        raise ConsentError(
            f"No valid consent found for client {client_id} for {consent_type}"
        )

    # Optionally verify specific consenter
    if actor_id and consent.consented_by != actor_id:
        raise ConsentError(
            f"Consent was given by {consent.consented_by}, not {actor_id}"
        )

    return consent


async def get_active_consent(
    session: AsyncSession,
    client_id: str,
    consent_type: Optional[str] = None,
) -> Optional[ConsentRecord]:
    """
    Get active consent for a client (returns None instead of raising).

    Args:
        session: Database session
        client_id: Client ID
        consent_type: Optional specific consent type

    Returns:
        ConsentRecord if found and valid, None otherwise
    """
    try:
        return await assert_consent(session, client_id, consent_type or "access")
    except ConsentError:
        return None


async def revoke_consent(
    session: AsyncSession,
    client_id: str,
    consent_type: str,
) -> int:
    """
    Revoke all active consents for a client.

    Args:
        session: Database session
        client_id: Client ID
        consent_type: Type of consent to revoke

    Returns:
        Number of records revoked
    """
    query = select(ConsentRecord).where(
        and_(
            ConsentRecord.client_id == client_id,
            ConsentRecord.consented_to == consent_type,
            ConsentRecord.revoked_at.is_(None),
        )
    )

    result = await session.execute(query)
    records = result.scalars().all()

    now = datetime.utcnow()
    for record in records:
        record.revoked_at = now

    await session.commit()
    return len(records)


async def create_consent(
    session: AsyncSession,
    client_id: str,
    consent_type: str,
    consented_by: str,
    consent_method: str = "digital",
    valid_until: Optional[datetime] = None,
    notes: Optional[str] = None,
) -> ConsentRecord:
    """
    Create a new consent record.

    Args:
        session: Database session
        client_id: Client ID
        consent_type: Type of consent (access, billing, research, export)
        consented_by: User ID who obtained consent
        consent_method: How consent was obtained (digital, written, verbal)
        valid_until: When consent expires (None = indefinite)
        notes: Optional notes about consent

    Returns:
        Created ConsentRecord
    """
    now = datetime.utcnow()

    consent = ConsentRecord(
        client_id=client_id,
        consented_to=consent_type,
        consented_by=consented_by,
        consent_given=now,
        consent_method=consent_method,
        valid_from=now,
        valid_until=valid_until,
        notes=notes,
    )

    session.add(consent)
    await session.commit()
    await session.refresh(consent)

    return consent
