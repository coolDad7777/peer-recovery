"""Client and consent record models."""
from datetime import date, datetime
from enum import Enum
from typing import Optional

from sqlalchemy import String, Date, ForeignKey, Integer, Boolean, Enum as SQLEnum, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship

from peer_recovery.db.models.base import UUIDBase
from peer_recovery.encryption.encrypted_type import EncryptedText


class RiskLevelEnum(str, Enum):
    """Client risk level."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Client(UUIDBase):
    """Peer recovery client profile."""

    __tablename__ = "clients"

    name: Mapped[str] = mapped_column(EncryptedText, nullable=False, index=True)
    date_of_birth: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    contact_info: Mapped[Optional[str]] = mapped_column(EncryptedText, nullable=True)

    recovery_start: Mapped[Optional[datetime]] = mapped_column(nullable=True, index=True)
    risk_level: Mapped[RiskLevelEnum] = mapped_column(
        SQLEnum(RiskLevelEnum),
        default=RiskLevelEnum.LOW,
        nullable=False,
        index=True,
    )

    last_contact: Mapped[Optional[datetime]] = mapped_column(nullable=True, index=True)
    assigned_peer_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)

    # Relationships
    assigned_peer = relationship("PeerSpecialist", foreign_keys=[assigned_peer_id])

    __table_args__ = (
        Index("ix_clients_risk_active", "risk_level", "is_active"),
        Index("ix_clients_peer_active", "assigned_peer_id", "is_active"),
    )


class ConsentRecord(UUIDBase):
    """HIPAA 42 CFR Part 2 consent tracking."""

    __tablename__ = "consent_records"

    client_id: Mapped[str] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    consented_to: Mapped[str] = mapped_column(String(255), nullable=False)
    consented_by: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    consent_given: Mapped[datetime] = mapped_column(nullable=False, index=True)
    consent_method: Mapped[str] = mapped_column(String(100), nullable=False)
    valid_from: Mapped[datetime] = mapped_column(nullable=False)
    valid_until: Mapped[Optional[datetime]] = mapped_column(nullable=True, index=True)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(nullable=True, index=True)

    notes: Mapped[Optional[str]] = mapped_column(EncryptedText, nullable=True)

    # Relationships
    client = relationship("Client")
    consented_by_user = relationship("PeerSpecialist", foreign_keys=[consented_by])

    __table_args__ = (
        Index("ix_consent_client_valid", "client_id", "valid_until"),
        Index("ix_consent_active", "revoked_at", "valid_until"),
    )
