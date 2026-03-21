"""User model with role-based access control."""
from enum import Enum
from typing import Optional

from sqlalchemy import String, Boolean, Index
from sqlalchemy.orm import Mapped, mapped_column

from peer_recovery.db.models.base import UUIDBase
from peer_recovery.encryption.encrypted_type import EncryptedText


class RoleEnum(str, Enum):
    """User role enumeration."""

    PEER = "peer"
    SUPERVISOR = "supervisor"
    ADMINISTRATOR = "administrator"


class PeerSpecialist(UUIDBase):
    """Peer recovery specialist user account."""

    __tablename__ = "users"

    username: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    email: Mapped[str] = mapped_column(EncryptedText, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[RoleEnum] = mapped_column(
        String(50),
        nullable=False,
        default=RoleEnum.PEER,
        index=True,
    )

    # 2FA
    totp_secret: Mapped[Optional[str]] = mapped_column(EncryptedText, nullable=True)
    totp_enrolled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Status
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)

    __table_args__ = (
        Index("ix_users_username_active", "username", "is_active"),
        Index("ix_users_role_active", "role", "is_active"),
    )
