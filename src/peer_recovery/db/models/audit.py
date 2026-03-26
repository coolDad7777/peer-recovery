"""Audit log model for compliance and security."""
from datetime import datetime
from enum import Enum
from typing import Optional

from sqlalchemy import String, BigInteger, Integer, Index, Text, ForeignKey, JSON
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from peer_recovery.db.models.base import Base


class AuditActionEnum(str, Enum):
    """Audit log action types."""

    READ = "READ"
    CREATE = "CREATE"
    UPDATE = "UPDATE"
    DELETE = "DELETE"
    LOGIN = "LOGIN"
    EXPORT = "EXPORT"
    CONSENT_CHECK = "CONSENT_CHECK"


class AuditLog(Base):
    """Immutable audit log entry (protected by DB trigger)."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(
        Integer().with_variant(BigInteger, "postgresql"),
        primary_key=True,
        autoincrement=True,
    )

    event_time: Mapped[datetime] = mapped_column(
        nullable=False,
        index=True,
        default=datetime.utcnow,
    )
    actor_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id"), nullable=True)
    actor_role: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    action: Mapped[AuditActionEnum] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )
    resource_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    resource_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    client_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)

    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    outcome: Mapped[str] = mapped_column(String(50), nullable=False)  # success/failure
    detail: Mapped[Optional[dict]] = mapped_column(JSON().with_variant(JSONB, "postgresql"), nullable=True)
    session_token_hash: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    __table_args__ = (
        Index("ix_audit_actor_time", "actor_id", "event_time"),
        Index("ix_audit_resource_time", "resource_type", "resource_id", "event_time"),
        Index("ix_audit_client_time", "client_id", "event_time"),
        Index("ix_audit_action_time", "action", "event_time"),
    )
