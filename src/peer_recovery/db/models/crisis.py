"""Crisis log model for crisis intervention tracking."""
from datetime import datetime
from typing import Optional
from enum import Enum

from sqlalchemy import String, ForeignKey, Integer, Boolean, Index, Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from peer_recovery.db.models.base import UUIDBase
from peer_recovery.encryption.encrypted_type import EncryptedText


class RiskLevelEnum(str, Enum):
    """Crisis risk level."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class CrisisLog(UUIDBase):
    """Crisis intervention log."""

    __tablename__ = "crisis_logs"

    client_id: Mapped[str] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    peer_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    contact_text: Mapped[str] = mapped_column(EncryptedText, nullable=False)
    risk_score: Mapped[int] = mapped_column(Integer, default=5, nullable=False, index=True)
    risk_level: Mapped[RiskLevelEnum] = mapped_column(
        SQLEnum(RiskLevelEnum),
        default=RiskLevelEnum.MEDIUM,
        nullable=False,
        index=True,
    )

    action_taken: Mapped[Optional[str]] = mapped_column(EncryptedText, nullable=True)
    escalated_to: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    escalation_needed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    escalated_at: Mapped[Optional[datetime]] = mapped_column(nullable=True, index=True)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(nullable=True, index=True)

    contact_timestamp: Mapped[datetime] = mapped_column(
        nullable=False,
        index=True,
        default=datetime.utcnow,
    )

    # Relationships
    client = relationship("Client", foreign_keys=[client_id])
    peer = relationship("PeerSpecialist", foreign_keys=[peer_id])
    supervisor = relationship("PeerSpecialist", foreign_keys=[escalated_to])

    __table_args__ = (
        Index("ix_crisis_client_timestamp", "client_id", "contact_timestamp"),
        Index("ix_crisis_escalation_needed", "escalation_needed", "contact_timestamp"),
    )
