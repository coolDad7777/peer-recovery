"""Audit log repository (append-only, immutable)."""
from datetime import datetime, timedelta
from typing import Optional, List

from sqlalchemy import select, and_, desc, func
from sqlalchemy.ext.asyncio import AsyncSession

from peer_recovery.db.models.audit import AuditLog, AuditActionEnum


class AuditRepository:
    """Audit log repository (read-only after insertion)."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.model = AuditLog

    async def create(
        self,
        action: AuditActionEnum | str,
        resource_type: str,
        outcome: str = "success",
        actor_id: Optional[str] = None,
        actor_role: Optional[str] = None,
        resource_id: Optional[str] = None,
        client_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        detail: Optional[dict] = None,
        session_token_hash: Optional[str] = None,
    ) -> AuditLog:
        """Create an immutable audit log entry."""
        log = AuditLog(
            event_time=datetime.utcnow(),
            action=action if isinstance(action, str) else action.value,
            resource_type=resource_type,
            outcome=outcome,
            actor_id=actor_id,
            actor_role=actor_role,
            resource_id=resource_id,
            client_id=client_id,
            ip_address=ip_address,
            user_agent=user_agent,
            detail=detail,
            session_token_hash=session_token_hash,
        )
        self.session.add(log)
        await self.session.commit()
        await self.session.refresh(log)
        return log

    async def get(self, id: int) -> Optional[AuditLog]:
        """Get an audit log by ID."""
        return await self.session.get(AuditLog, id)

    async def get_by_actor(
        self,
        actor_id: str,
        limit: int = 100,
        offset: int = 0,
    ) -> List[AuditLog]:
        """Get audit logs for a specific actor."""
        query = select(AuditLog).where(
            AuditLog.actor_id == actor_id
        ).order_by(desc(AuditLog.event_time)).limit(limit).offset(offset)
        result = await self.session.execute(query)
        return result.scalars().all()

    async def get_by_client(
        self,
        client_id: str,
        limit: int = 100,
    ) -> List[AuditLog]:
        """Get all audit logs related to a client."""
        query = select(AuditLog).where(
            AuditLog.client_id == client_id
        ).order_by(desc(AuditLog.event_time)).limit(limit)
        result = await self.session.execute(query)
        return result.scalars().all()

    async def get_by_resource(
        self,
        resource_type: str,
        resource_id: Optional[str] = None,
        limit: int = 100,
    ) -> List[AuditLog]:
        """Get audit logs by resource type/ID."""
        if resource_id:
            query = select(AuditLog).where(
                and_(
                    AuditLog.resource_type == resource_type,
                    AuditLog.resource_id == resource_id,
                )
            )
        else:
            query = select(AuditLog).where(
                AuditLog.resource_type == resource_type
            )
        query = query.order_by(desc(AuditLog.event_time)).limit(limit)
        result = await self.session.execute(query)
        return result.scalars().all()

    async def get_by_action(
        self,
        action: AuditActionEnum | str,
        limit: int = 100,
    ) -> List[AuditLog]:
        """Get audit logs by action type."""
        action_str = action if isinstance(action, str) else action.value
        query = select(AuditLog).where(
            AuditLog.action == action_str
        ).order_by(desc(AuditLog.event_time)).limit(limit)
        result = await self.session.execute(query)
        return result.scalars().all()

    async def get_recent(
        self,
        hours: int = 24,
        limit: int = 100,
    ) -> List[AuditLog]:
        """Get recent audit logs."""
        cutoff = datetime.utcnow() - timedelta(hours=hours)
        query = select(AuditLog).where(
            AuditLog.event_time >= cutoff
        ).order_by(desc(AuditLog.event_time)).limit(limit)
        result = await self.session.execute(query)
        return result.scalars().all()

    async def count(self) -> int:
        """Count total audit logs."""
        result = await self.session.execute(
            select(func.count(AuditLog.id))
        )
        return result.scalar() or 0

    async def count_failures(self) -> int:
        """Count failed audit entries."""
        result = await self.session.execute(
            select(func.count(AuditLog.id)).where(
                AuditLog.outcome == "failure"
            )
        )
        return result.scalar() or 0

    # Note: No update() or delete() methods — audit logs are immutable
    # Database triggers prevent UPDATE/DELETE on the audit_logs table
