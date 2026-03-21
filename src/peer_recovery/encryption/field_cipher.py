"""Field-level encryption using Fernet AES-256."""
from cryptography.fernet import Fernet, MultiFernet, InvalidToken
import base64


class FieldCipher:
    """Encrypt/decrypt individual fields using Fernet (AES-256-CBC)."""

    def __init__(self, primary_key: str, old_key: str | None = None):
        """
        Initialize cipher with primary and optional old key for rotation.

        Args:
            primary_key: Base64-encoded Fernet key
            old_key: Previous key for decryption during rotation
        """
        try:
            # Validate primary key
            if not primary_key:
                raise ValueError("primary_key cannot be empty")

            Fernet(primary_key.encode() if isinstance(primary_key, str) else primary_key)

            keys = [primary_key.encode() if isinstance(primary_key, str) else primary_key]
            if old_key:
                keys.append(old_key.encode() if isinstance(old_key, str) else old_key)

            self.cipher = MultiFernet([Fernet(k) for k in keys])
            self.primary_key = primary_key
        except Exception as e:
            raise ValueError(f"Invalid encryption key format: {e}")

    def encrypt(self, plaintext: str) -> str:
        """
        Encrypt a string.

        Args:
            plaintext: Plain text to encrypt

        Returns:
            Base64-encoded ciphertext
        """
        if not plaintext:
            return ""

        ciphertext = self.cipher.encrypt(plaintext.encode("utf-8"))
        return ciphertext.decode("utf-8")

    def decrypt(self, ciphertext: str) -> str:
        """
        Decrypt a string.

        Args:
            ciphertext: Base64-encoded ciphertext

        Returns:
            Decrypted plain text
        """
        if not ciphertext:
            return ""

        try:
            plaintext = self.cipher.decrypt(ciphertext.encode("utf-8"))
            return plaintext.decode("utf-8")
        except InvalidToken as e:
            raise ValueError(f"Decryption failed: {e}")
