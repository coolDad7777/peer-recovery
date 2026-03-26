"""Base ORM model with common columns."""
from datetime import datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID


class Base(DeclarativeBase):
    """Base class for all ORM models."""

    pass


class TimestampedBase(Base):
    """Base class with created_at and updated_at timestamps."""

    __abstract__ = True

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class UUIDBase(TimestampedBase):
    """Base class with UUID primary key."""

    __abstract__ = True

    id: Mapped[str] = mapped_column(
        String(36).with_variant(UUID(as_uuid=False), "postgresql"),
        primary_key=True,
        default=lambda: str(uuid4()),
        index=True,
    )
