"""Crisis log repository."""
from datetime import datetime, timedelta
from typing import Optional, List

from sqlalchemy import select, and_, desc, func
from sqlalchemy.ext.asyncio import AsyncSession

from peer_recovery.db.models.crisis import CrisisLog
from peer_recovery.db.repositories.base import BaseRepository


class CrisisRepository(BaseRepository[CrisisLog]):
    """Crisis log repository."""

    def __init__(self, session: AsyncSession):
        super().__init__(session, CrisisLog)

    async def get_by_client(self, client_id: str, limit: int = 50) -> List[CrisisLog]:
        """Get crisis logs for a client."""
        query = select(CrisisLog).where(
            CrisisLog.client_id == client_id
        ).order_by(desc(CrisisLog.contact_timestamp)).limit(limit)
        result = await self.session.execute(query)
        return result.scalars().all()

    async def get_unresolved(self) -> List[CrisisLog]:
        """Get all unresolved crisis logs."""
        query = select(CrisisLog).where(
            CrisisLog.resolved_at.is_(None)
        ).order_by(desc(CrisisLog.contact_timestamp))
        result = await self.session.execute(query)
        return result.scalars().all()

    async def get_escalated(self) -> List[CrisisLog]:
        """Get all escalated crisis logs."""
        query = select(CrisisLog).where(
            CrisisLog.escalation_needed == True
        ).order_by(desc(CrisisLog.contact_timestamp))
        result = await self.session.execute(query)
        return result.scalars().all()

    async def get_critical(self) -> List[CrisisLog]:
        """Get all critical risk level logs."""
        query = select(CrisisLog).where(
            CrisisLog.risk_level == "critical"
        ).order_by(desc(CrisisLog.contact_timestamp))
        result = await self.session.execute(query)
        return result.scalars().all()

    async def get_recent_for_client(
        self,
        client_id: str,
        hours: int = 24,
    ) -> List[CrisisLog]:
        """Get crisis logs from the last N hours for a client."""
        cutoff = datetime.utcnow() - timedelta(hours=hours)
        query = select(CrisisLog).where(
            and_(
                CrisisLog.client_id == client_id,
                CrisisLog.contact_timestamp >= cutoff,
            )
        ).order_by(desc(CrisisLog.contact_timestamp))
        result = await self.session.execute(query)
        return result.scalars().all()

    async def count_unresolved(self) -> int:
        """Count unresolved crisis logs."""
        result = await self.session.execute(
            select(func.count(CrisisLog.id)).where(
                CrisisLog.resolved_at.is_(None)
            )
        )
        return result.scalar() or 0

    async def count_escalated(self) -> int:
        """Count escalated crisis logs."""
        result = await self.session.execute(
            select(func.count(CrisisLog.id)).where(
                CrisisLog.escalation_needed == True
            )
        )
        return result.scalar() or 0

    async def mark_resolved(self, crisis_id: str) -> Optional[CrisisLog]:
        """Mark a crisis log as resolved."""
        return await self.update(crisis_id, resolved_at=datetime.utcnow())

    async def escalate(
        self,
        crisis_id: str,
        escalated_to: str,
    ) -> Optional[CrisisLog]:
        """Mark a crisis as escalated to a supervisor."""
        return await self.update(
            crisis_id,
            escalation_needed=True,
            escalated_to=escalated_to,
            escalated_at=datetime.utcnow(),
        )
