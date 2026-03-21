"""SQLAlchemy TypeDecorator for encrypted text fields."""
from typing import Any, Optional

from sqlalchemy import String, TypeDecorator, Text

# Global key manager instance
_key_manager = None


def set_encryption_key_manager(key_manager) -> None:
    """Set global key manager for encryption."""
    global _key_manager
    _key_manager = key_manager


def get_encryption_key_manager():
    """Get global key manager."""
    return _key_manager


class EncryptedText(TypeDecorator):
    """SQLAlchemy type for encrypted text fields."""

    impl = Text
    cache_ok = True

    def process_bind_param(self, value: Any, dialect: Any) -> Optional[str]:
        """Encrypt on INSERT/UPDATE."""
        if value is None:
            return None

        km = get_encryption_key_manager()
        if km is None:
            raise RuntimeError("Encryption key manager not initialized")

        return km.encrypt(str(value))

    def process_result_value(self, value: Any, dialect: Any) -> Optional[str]:
        """Decrypt on SELECT."""
        if value is None:
            return None

        km = get_encryption_key_manager()
        if km is None:
            raise RuntimeError("Encryption key manager not initialized")

        return km.decrypt(value)
