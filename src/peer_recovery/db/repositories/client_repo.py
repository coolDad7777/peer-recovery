"""Client repository with consent enforcement."""
from typing import Optional, List

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from peer_recovery.db.models.client import Client
from peer_recovery.db.repositories.base import BaseRepository
from peer_recovery.compliance.consent import assert_consent, ConsentError


class ClientRepository(BaseRepository[Client]):
    """Client repository with 42 CFR consent gates."""

    def __init__(self, session: AsyncSession):
        super().__init__(session, Client)

    async def get_by_username(self, assigned_peer_id: str) -> List[Client]:
        """Get all active clients assigned to a peer."""
        query = select(Client).where(
            (Client.assigned_peer_id == assigned_peer_id) & (Client.is_active == True)
        )
        result = await self.session.execute(query)
        return result.scalars().all()

    async def get_active(self) -> List[Client]:
        """Get all active clients."""
        query = select(Client).where(Client.is_active == True)
        result = await self.session.execute(query)
        return result.scalars().all()

    async def get_by_risk_level(self, risk_level: str) -> List[Client]:
        """Get clients by risk level."""
        query = select(Client).where(
            (Client.risk_level == risk_level) & (Client.is_active == True)
        )
        result = await self.session.execute(query)
        return result.scalars().all()

    async def get_with_consent_check(
        self,
        client_id: str,
        consent_type: str = "access",
    ) -> Optional[Client]:
        """
        Get a client after verifying consent (42 CFR Part 2 gate).

        Args:
            client_id: Client ID
            consent_type: Type of consent required

        Returns:
            Client if consent valid, None if not found

        Raises:
            ConsentError: If consent not found
        """
        # First check consent
        await assert_consent(
            self.session,
            client_id,
            consent_type,
        )

        # Then return client
        return await self.get(client_id)

    async def deactivate(self, client_id: str) -> Optional[Client]:
        """Soft-delete a client."""
        return await self.update(client_id, is_active=False)
