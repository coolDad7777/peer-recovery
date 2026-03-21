"""Training progress model."""
from datetime import datetime
from typing import Optional
from enum import Enum

from sqlalchemy import String, ForeignKey, Integer, Index, Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from peer_recovery.db.models.base import UUIDBase


class TrainingStatusEnum(str, Enum):
    """Training completion status."""

    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"


class TrainingProgress(UUIDBase):
    """User training module progress."""

    __tablename__ = "training_progress"

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    module_id: Mapped[str] = mapped_column(String(100), nullable=False)
    module_name: Mapped[str] = mapped_column(String(255), nullable=False)

    progress: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[TrainingStatusEnum] = mapped_column(
        SQLEnum(TrainingStatusEnum),
        default=TrainingStatusEnum.NOT_STARTED,
        nullable=False,
    )

    last_completed: Mapped[Optional[datetime]] = mapped_column(nullable=True, index=True)
    score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Relationships
    user = relationship("PeerSpecialist", foreign_keys=[user_id])

    __table_args__ = (
        Index("ix_training_user_module", "user_id", "module_id", unique=True),
        Index("ix_training_status", "status", "user_id"),
    )
