"""Encryption key management with rotation support."""
from peer_recovery.encryption.field_cipher import FieldCipher


class KeyManager:
    """Manages encryption keys and provides cipher instances."""

    def __init__(self, primary_key: str, old_key: str | None = None):
        """
        Initialize key manager.

        Args:
            primary_key: Base64-encoded Fernet key
            old_key: Previous key for rotation
        """
        self.primary_key = primary_key
        self.old_key = old_key
        self._cipher = FieldCipher(primary_key, old_key)

    def get_cipher(self) -> FieldCipher:
        """Get field cipher for encryption/decryption."""
        return self._cipher

    def encrypt(self, plaintext: str) -> str:
        """Encrypt a value."""
        return self._cipher.encrypt(plaintext)

    def decrypt(self, ciphertext: str) -> str:
        """Decrypt a value."""
        return self._cipher.decrypt(ciphertext)

    @staticmethod
    def generate_key() -> str:
        """Generate a new Fernet key."""
        from cryptography.fernet import Fernet

        return Fernet.generate_key().decode("utf-8")
