"""Recovery session repository."""
from datetime import datetime, timedelta
from typing import Optional, List

from sqlalchemy import select, and_, desc
from sqlalchemy.ext.asyncio import AsyncSession

from peer_recovery.db.models.session import RecoverySession
from peer_recovery.db.repositories.base import BaseRepository


class SessionRepository(BaseRepository[RecoverySession]):
    """Recovery session repository."""

    def __init__(self, session: AsyncSession):
        super().__init__(session, RecoverySession)

    async def get_by_client(self, client_id: str, limit: int = 50) -> List[RecoverySession]:
        """Get sessions for a client, ordered by most recent first."""
        query = select(RecoverySession).where(
            RecoverySession.client_id == client_id
        ).order_by(desc(RecoverySession.session_timestamp)).limit(limit)
        result = await self.session.execute(query)
        return result.scalars().all()

    async def get_by_peer(self, peer_id: str, limit: int = 50) -> List[RecoverySession]:
        """Get sessions conducted by a peer, ordered by most recent first."""
        query = select(RecoverySession).where(
            RecoverySession.peer_id == peer_id
        ).order_by(desc(RecoverySession.session_timestamp)).limit(limit)
        result = await self.session.execute(query)
        return result.scalars().all()

    async def get_high_risk_sessions(self, min_risk_score: int = 7) -> List[RecoverySession]:
        """Get sessions with high risk scores."""
        query = select(RecoverySession).where(
            RecoverySession.risk_score >= min_risk_score
        ).order_by(desc(RecoverySession.session_timestamp))
        result = await self.session.execute(query)
        return result.scalars().all()

    async def get_recent_sessions(
        self,
        client_id: str,
        hours: int = 24,
    ) -> List[RecoverySession]:
        """Get sessions from the last N hours for a client."""
        cutoff = datetime.utcnow() - timedelta(hours=hours)
        query = select(RecoverySession).where(
            and_(
                RecoverySession.client_id == client_id,
                RecoverySession.session_timestamp >= cutoff,
            )
        ).order_by(desc(RecoverySession.session_timestamp))
        result = await self.session.execute(query)
        return result.scalars().all()

    async def count_by_client(self, client_id: str) -> int:
        """Count sessions for a client."""
        from sqlalchemy import func
        result = await self.session.execute(
            select(func.count(RecoverySession.id)).where(
                RecoverySession.client_id == client_id
            )
        )
        return result.scalar() or 0

    async def get_by_billing_code(self, billing_code: str) -> List[RecoverySession]:
        """Get sessions by billing code."""
        query = select(RecoverySession).where(
            RecoverySession.billing_code == billing_code
        )
        result = await self.session.execute(query)
        return result.scalars().all()
