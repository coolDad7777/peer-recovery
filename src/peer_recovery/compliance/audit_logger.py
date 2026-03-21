"""Audit logging for HIPAA compliance."""
import hashlib
import logging
from datetime import datetime
from typing import Optional, Any, Dict

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from peer_recovery.db.models.audit import AuditLog, AuditActionEnum


# Configure structlog
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        structlog.processors.JSONRenderer(),
    ],
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger()
stdlib_logger = logging.getLogger("peer_recovery.audit")


class AuditLogger:
    """Log security and compliance events."""

    def __init__(self, session_factory):
        self.session_factory = session_factory

    async def log_event(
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
        detail: Optional[Dict[str, Any]] = None,
        session_token: Optional[str] = None,
    ) -> AuditLog:
        """
        Log an audit event to both structlog and database.

        Args:
            action: Action type (READ, CREATE, UPDATE, DELETE, etc)
            resource_type: Type of resource being accessed
            outcome: success or failure
            actor_id: User ID performing action
            actor_role: User role
            resource_id: ID of resource being accessed
            client_id: Client ID if applicable (for consent checks)
            ip_address: Request IP
            user_agent: Request user agent
            detail: Additional JSON detail
            session_token: Session token to hash for comparison

        Returns:
            Created AuditLog record
        """
        # Log to structlog
        logger.info(
            "audit_event",
            action=action if isinstance(action, str) else action.value,
            resource_type=resource_type,
            outcome=outcome,
            actor_id=actor_id,
            client_id=client_id,
            resource_id=resource_id,
        )

        # Hash token for anonymized logging
        session_token_hash = None
        if session_token:
            session_token_hash = hashlib.sha256(
                session_token.encode()
            ).hexdigest()

        # Create database record
        async with self.session_factory() as session:
            audit_log = AuditLog(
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
            session.add(audit_log)
            await session.commit()
            await session.refresh(audit_log)

        return audit_log

    async def log_read(
        self,
        resource_type: str,
        resource_id: Optional[str] = None,
        client_id: Optional[str] = None,
        **kwargs,
    ) -> AuditLog:
        """Log a READ action."""
        return await self.log_event(
            action=AuditActionEnum.READ,
            resource_type=resource_type,
            resource_id=resource_id,
            client_id=client_id,
            **kwargs,
        )

    async def log_create(
        self,
        resource_type: str,
        resource_id: Optional[str] = None,
        client_id: Optional[str] = None,
        **kwargs,
    ) -> AuditLog:
        """Log a CREATE action."""
        return await self.log_event(
            action=AuditActionEnum.CREATE,
            resource_type=resource_type,
            resource_id=resource_id,
            client_id=client_id,
            **kwargs,
        )

    async def log_consent_check(
        self,
        client_id: str,
        outcome: str = "success",
        **kwargs,
    ) -> AuditLog:
        """Log a consent check."""
        return await self.log_event(
            action=AuditActionEnum.CONSENT_CHECK,
            resource_type="consent",
            client_id=client_id,
            outcome=outcome,
            **kwargs,
        )

    async def log_export(
        self,
        resource_type: str,
        client_id: str,
        **kwargs,
    ) -> AuditLog:
        """Log an EXPORT action."""
        return await self.log_event(
            action=AuditActionEnum.EXPORT,
            resource_type=resource_type,
            client_id=client_id,
            **kwargs,
        )

    async def log_login(
        self,
        actor_id: str,
        actor_role: str,
        outcome: str = "success",
        **kwargs,
    ) -> AuditLog:
        """Log a LOGIN action."""
        return await self.log_event(
            action=AuditActionEnum.LOGIN,
            resource_type="auth",
            actor_id=actor_id,
            actor_role=actor_role,
            outcome=outcome,
            **kwargs,
        )
