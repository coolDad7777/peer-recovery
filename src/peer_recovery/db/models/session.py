"""Recovery session model."""
from datetime import datetime
from typing import Optional

from sqlalchemy import String, ForeignKey, Integer, Index, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from peer_recovery.db.models.base import UUIDBase
from peer_recovery.encryption.encrypted_type import EncryptedText


class RecoverySession(UUIDBase):
    """Peer-client recovery session record."""

    __tablename__ = "recovery_sessions"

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

    session_type: Mapped[str] = mapped_column(String(100), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(EncryptedText, nullable=True)
    soap_note: Mapped[Optional[str]] = mapped_column(EncryptedText, nullable=True)
    billing_code: Mapped[Optional[str]] = mapped_column(String(20), nullable=True, index=True)

    risk_score: Mapped[int] = mapped_column(Integer, default=1, nullable=False, index=True)
    audio_path: Mapped[Optional[str]] = mapped_column(EncryptedText, nullable=True)

    session_timestamp: Mapped[datetime] = mapped_column(
        nullable=False,
        index=True,
        default=datetime.utcnow,
    )

    # Relationships
    client = relationship("Client", foreign_keys=[client_id])
    peer = relationship("PeerSpecialist", foreign_keys=[peer_id])

    __table_args__ = (
        Index("ix_sessions_client_timestamp", "client_id", "session_timestamp"),
        Index("ix_sessions_peer_timestamp", "peer_id", "session_timestamp"),
    )
