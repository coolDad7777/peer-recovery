"""Pytest configuration and fixtures."""
import asyncio
from typing import AsyncGenerator

import pytest
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from faker import Faker

from peer_recovery.config import Settings
from peer_recovery.db.models.base import Base
from peer_recovery.db.models.user import PeerSpecialist
from peer_recovery.auth.tokens import TokenManager
from peer_recovery.auth.totp import TOTPManager
from peer_recovery.encryption.key_manager import KeyManager
from peer_recovery.encryption.encrypted_type import set_encryption_key_manager
from peer_recovery.compliance.audit_logger import AuditLogger
from peer_recovery.ai.interfaces import AIRegistry


@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
async def settings():
    """Get test settings."""
    return Settings(
        database_url="sqlite+aiosqlite:///:memory:",
        redis_url="redis://localhost:6379/1",
        debug=True,
    )


@pytest.fixture
async def db_engine(settings: Settings):
    """Create test database engine."""
    engine = create_async_engine(
        settings.database_url,
        echo=False,
    )

    # Create tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    # Cleanup
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    await engine.dispose()


@pytest.fixture
async def session_factory(db_engine):
    """Create session factory."""
    factory = async_sessionmaker(
        db_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    return factory


@pytest.fixture
async def session(session_factory) -> AsyncGenerator[AsyncSession, None]:
    """Get a database session."""
    async with session_factory() as sess:
        yield sess


@pytest.fixture
def key_manager(settings: Settings):
    """Create key manager with test key."""
    key = KeyManager.generate_key()
    km = KeyManager(primary_key=key)
    set_encryption_key_manager(km)
    return km


@pytest.fixture
def token_manager(settings: Settings):
    """Create token manager."""
    return TokenManager(settings)


@pytest.fixture
def totp_manager():
    """Create TOTP manager."""
    return TOTPManager()


@pytest.fixture
async def audit_logger(session_factory):
    """Create audit logger."""
    return AuditLogger(session_factory)


@pytest.fixture
def ai_registry():
    """Create AI registry with mock implementations."""
    return AIRegistry.build_mock_registry()


@pytest.fixture
def faker():
    """Create faker instance."""
    return Faker()


@pytest.fixture
async def test_user(session: AsyncSession, key_manager: KeyManager, settings: Settings):
    """Create test user."""
    from peer_recovery.services.auth_service import AuthService
    from peer_recovery.auth.rbac import Role

    service = AuthService(
        session_factory=None,  # Not needed for this
        token_manager=TokenManager(settings),
        totp_manager=TOTPManager(),
        audit_logger=None,  # Not needed for this
    )

    user = PeerSpecialist(
        username="testuser",
        email="test@example.com",
        hashed_password=service.hash_password("testpass123"),
        role=Role.PEER.value,
        is_active=True,
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)

    return user


@pytest.fixture
async def test_client(session: AsyncSession, test_user: PeerSpecialist):
    """Create test client."""
    from peer_recovery.db.models.client import Client

    client = Client(
        name="Test Client",
        assigned_peer_id=test_user.id,
        is_active=True,
    )
    session.add(client)
    await session.commit()
    await session.refresh(client)

    return client


@pytest.fixture
async def test_consent(session: AsyncSession, test_client, test_user: PeerSpecialist):
    """Create valid consent record for test client."""
    from peer_recovery.db.models.client import ConsentRecord
    from datetime import datetime, timedelta

    consent = ConsentRecord(
        client_id=test_client.id,
        consented_to="access",
        consented_by=test_user.id,
        consent_given=datetime.utcnow(),
        consent_method="digital",
        valid_from=datetime.utcnow(),
        valid_until=datetime.utcnow() + timedelta(days=365),
    )
    session.add(consent)
    await session.commit()
    await session.refresh(consent)

    return consent
