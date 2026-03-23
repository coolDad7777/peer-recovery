"""Tests for 42 CFR Part 2 consent verification."""
from datetime import datetime, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from peer_recovery.compliance.consent import (
    assert_consent,
    create_consent,
    revoke_consent,
    get_active_consent,
    ConsentError,
)
from peer_recovery.db.models.client import ConsentRecord


@pytest.mark.asyncio
async def test_assert_consent_with_valid_record(session, test_consent, test_client, test_user):
    result = await assert_consent(session, test_client.id, "access")
    assert result is not None
    assert result.client_id == test_client.id


@pytest.mark.asyncio
async def test_assert_consent_raises_when_no_consent(session, test_client):
    with pytest.raises(ConsentError, match="No valid consent found"):
        await assert_consent(session, test_client.id, "billing")


@pytest.mark.asyncio
async def test_assert_consent_raises_for_unknown_client(session):
    with pytest.raises(ConsentError):
        await assert_consent(session, "nonexistent-client-id", "access")


@pytest.mark.asyncio
async def test_assert_consent_raises_for_revoked(session, test_client, test_user):
    # Create and revoke consent
    consent = await create_consent(
        session, test_client.id, "billing", test_user.id, valid_until=None
    )
    await revoke_consent(session, test_client.id, "billing")
    with pytest.raises(ConsentError):
        await assert_consent(session, test_client.id, "billing")


@pytest.mark.asyncio
async def test_assert_consent_raises_for_expired(session, test_client, test_user):
    expired = ConsentRecord(
        client_id=test_client.id,
        consented_to="research",
        consented_by=test_user.id,
        consent_given=datetime.utcnow() - timedelta(days=400),
        consent_method="digital",
        valid_from=datetime.utcnow() - timedelta(days=400),
        valid_until=datetime.utcnow() - timedelta(days=1),
    )
    session.add(expired)
    await session.commit()

    with pytest.raises(ConsentError):
        await assert_consent(session, test_client.id, "research")


@pytest.mark.asyncio
async def test_create_consent_creates_record(session, test_client, test_user):
    record = await create_consent(
        session,
        test_client.id,
        "billing",
        test_user.id,
        consent_method="written",
        valid_until=datetime.utcnow() + timedelta(days=90),
        notes="Consent obtained in person",
    )
    assert record.id is not None
    assert record.client_id == test_client.id
    assert record.consented_to == "billing"
    assert record.consented_by == test_user.id
    assert record.consent_method == "written"
    assert record.notes == "Consent obtained in person"
    assert record.revoked_at is None


@pytest.mark.asyncio
async def test_create_consent_with_no_expiry(session, test_client, test_user):
    record = await create_consent(
        session, test_client.id, "export", test_user.id
    )
    assert record.valid_until is None


@pytest.mark.asyncio
async def test_revoke_consent_marks_revoked_at(session, test_client, test_user):
    await create_consent(session, test_client.id, "research", test_user.id)
    count = await revoke_consent(session, test_client.id, "research")
    assert count == 1


@pytest.mark.asyncio
async def test_revoke_consent_returns_zero_for_nonexistent(session, test_client):
    count = await revoke_consent(session, test_client.id, "nonexistent_type")
    assert count == 0


@pytest.mark.asyncio
async def test_revoke_consent_multiple_records(session, test_client, test_user):
    await create_consent(session, test_client.id, "access", test_user.id)
    await create_consent(session, test_client.id, "access", test_user.id)
    count = await revoke_consent(session, test_client.id, "access")
    assert count >= 2


@pytest.mark.asyncio
async def test_get_active_consent_returns_record(session, test_consent, test_client):
    result = await get_active_consent(session, test_client.id, "access")
    assert result is not None


@pytest.mark.asyncio
async def test_get_active_consent_returns_none_when_missing(session, test_client):
    result = await get_active_consent(session, test_client.id, "billing")
    assert result is None


@pytest.mark.asyncio
async def test_assert_consent_actor_id_mismatch(session, test_client, test_user):
    """Consent given by one user, checked for another."""
    await create_consent(session, test_client.id, "billing", test_user.id)
    with pytest.raises(ConsentError, match="Consent was given by"):
        await assert_consent(session, test_client.id, "billing", actor_id="other-user-id")
