"""Tests for field-level encryption (FieldCipher and KeyManager)."""
import pytest

from peer_recovery.encryption.field_cipher import FieldCipher
from peer_recovery.encryption.key_manager import KeyManager


class TestFieldCipher:
    """Tests for FieldCipher encrypt/decrypt operations."""

    def test_encrypt_produces_different_output(self):
        key = KeyManager.generate_key()
        cipher = FieldCipher(primary_key=key)
        plaintext = "sensitive patient data"
        ciphertext = cipher.encrypt(plaintext)
        assert ciphertext != plaintext

    def test_roundtrip_encrypt_decrypt(self):
        key = KeyManager.generate_key()
        cipher = FieldCipher(primary_key=key)
        plaintext = "John Doe"
        assert cipher.decrypt(cipher.encrypt(plaintext)) == plaintext

    def test_encrypt_empty_string_returns_empty(self):
        key = KeyManager.generate_key()
        cipher = FieldCipher(primary_key=key)
        assert cipher.encrypt("") == ""
        assert cipher.decrypt("") == ""

    def test_different_ciphertexts_for_same_plaintext(self):
        """Fernet uses random IV, so same plaintext -> different ciphertext each time."""
        key = KeyManager.generate_key()
        cipher = FieldCipher(primary_key=key)
        ct1 = cipher.encrypt("test")
        ct2 = cipher.encrypt("test")
        assert ct1 != ct2  # Different due to random IV

    def test_decrypt_with_wrong_key_raises(self):
        key1 = KeyManager.generate_key()
        key2 = KeyManager.generate_key()
        cipher1 = FieldCipher(primary_key=key1)
        cipher2 = FieldCipher(primary_key=key2)
        ciphertext = cipher1.encrypt("secret")
        with pytest.raises(ValueError, match="Decryption failed"):
            cipher2.decrypt(ciphertext)

    def test_invalid_key_raises_value_error(self):
        with pytest.raises(ValueError, match="Invalid encryption key format"):
            FieldCipher(primary_key="not-a-valid-key")

    def test_empty_primary_key_raises(self):
        with pytest.raises(ValueError):
            FieldCipher(primary_key="")

    def test_key_rotation_decrypt_with_old_key(self):
        """Data encrypted with old key should be decryptable after rotation."""
        old_key = KeyManager.generate_key()
        new_key = KeyManager.generate_key()

        old_cipher = FieldCipher(primary_key=old_key)
        ciphertext = old_cipher.encrypt("patient notes")

        # After rotation, new cipher can decrypt old data
        rotated_cipher = FieldCipher(primary_key=new_key, old_key=old_key)
        assert rotated_cipher.decrypt(ciphertext) == "patient notes"

    def test_key_rotation_encrypts_with_new_key(self):
        """After rotation, new data is encrypted with new key."""
        old_key = KeyManager.generate_key()
        new_key = KeyManager.generate_key()

        rotated_cipher = FieldCipher(primary_key=new_key, old_key=old_key)
        ciphertext = rotated_cipher.encrypt("new data")

        # New key alone can decrypt (it was encrypted with new key)
        new_cipher = FieldCipher(primary_key=new_key)
        assert new_cipher.decrypt(ciphertext) == "new data"

    def test_unicode_content(self):
        key = KeyManager.generate_key()
        cipher = FieldCipher(primary_key=key)
        plaintext = "Café résumé 日本語"
        assert cipher.decrypt(cipher.encrypt(plaintext)) == plaintext

    def test_long_content(self):
        key = KeyManager.generate_key()
        cipher = FieldCipher(primary_key=key)
        plaintext = "A" * 10000
        assert cipher.decrypt(cipher.encrypt(plaintext)) == plaintext


class TestKeyManager:
    """Tests for KeyManager."""

    def test_generate_key_returns_valid_key(self):
        key = KeyManager.generate_key()
        assert isinstance(key, str)
        assert len(key) > 0
        # Should be usable as a Fernet key (valid base64)
        FieldCipher(primary_key=key)  # Should not raise

    def test_generate_key_produces_unique_keys(self):
        k1 = KeyManager.generate_key()
        k2 = KeyManager.generate_key()
        assert k1 != k2

    def test_encrypt_decrypt_roundtrip(self):
        key = KeyManager.generate_key()
        km = KeyManager(primary_key=key)
        plaintext = "test value"
        assert km.decrypt(km.encrypt(plaintext)) == plaintext

    def test_get_cipher_returns_field_cipher(self):
        key = KeyManager.generate_key()
        km = KeyManager(primary_key=key)
        cipher = km.get_cipher()
        assert isinstance(cipher, FieldCipher)

    def test_with_old_key_supports_rotation(self):
        old_key = KeyManager.generate_key()
        old_km = KeyManager(primary_key=old_key)
        ciphertext = old_km.encrypt("legacy data")

        new_key = KeyManager.generate_key()
        new_km = KeyManager(primary_key=new_key, old_key=old_key)
        assert new_km.decrypt(ciphertext) == "legacy data"
