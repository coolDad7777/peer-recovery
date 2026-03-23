"""Tests for field-level encryption."""
import pytest

from peer_recovery.encryption.field_cipher import FieldCipher
from peer_recovery.encryption.key_manager import KeyManager
from peer_recovery.encryption.encrypted_type import (
    EncryptedText,
    set_encryption_key_manager,
    get_encryption_key_manager,
)


@pytest.fixture
def key():
    return KeyManager.generate_key()


@pytest.fixture
def cipher(key):
    return FieldCipher(key)


@pytest.fixture
def key_manager(key):
    km = KeyManager(primary_key=key)
    set_encryption_key_manager(km)
    return km


class TestFieldCipher:
    def test_encrypt_returns_non_empty_string(self, cipher):
        result = cipher.encrypt("hello world")
        assert result
        assert result != "hello world"

    def test_decrypt_round_trip(self, cipher):
        plaintext = "sensitive data"
        assert cipher.decrypt(cipher.encrypt(plaintext)) == plaintext

    def test_encrypt_empty_returns_empty(self, cipher):
        assert cipher.encrypt("") == ""

    def test_decrypt_empty_returns_empty(self, cipher):
        assert cipher.decrypt("") == ""

    def test_different_ciphertexts_same_plaintext(self, cipher):
        # Fernet uses random IV, so same plaintext → different ciphertext
        ct1 = cipher.encrypt("same text")
        ct2 = cipher.encrypt("same text")
        assert ct1 != ct2

    def test_decrypt_invalid_raises_value_error(self, cipher):
        with pytest.raises(ValueError):
            cipher.decrypt("not-valid-ciphertext")

    def test_invalid_key_raises_value_error(self):
        with pytest.raises(ValueError):
            FieldCipher("bad-key")

    def test_empty_key_raises_value_error(self):
        with pytest.raises(ValueError):
            FieldCipher("")

    def test_key_rotation_can_decrypt_with_old_key(self):
        old_key = KeyManager.generate_key()
        new_key = KeyManager.generate_key()
        old_cipher = FieldCipher(old_key)
        ciphertext = old_cipher.encrypt("secret")

        # New cipher with old_key as fallback
        rotation_cipher = FieldCipher(new_key, old_key=old_key)
        assert rotation_cipher.decrypt(ciphertext) == "secret"

    def test_unicode_round_trip(self, cipher):
        text = "héllo wörld 🔐"
        assert cipher.decrypt(cipher.encrypt(text)) == text


class TestKeyManager:
    def test_generate_key_is_valid_fernet_key(self):
        key = KeyManager.generate_key()
        # Should work with FieldCipher without raising
        FieldCipher(key)

    def test_generate_key_unique(self):
        assert KeyManager.generate_key() != KeyManager.generate_key()

    def test_encrypt_decrypt(self, key):
        km = KeyManager(primary_key=key)
        ciphertext = km.encrypt("test value")
        assert km.decrypt(ciphertext) == "test value"

    def test_get_cipher_returns_field_cipher(self, key):
        km = KeyManager(primary_key=key)
        assert isinstance(km.get_cipher(), FieldCipher)

    def test_rotation_with_old_key(self):
        old_key = KeyManager.generate_key()
        new_key = KeyManager.generate_key()

        old_km = KeyManager(primary_key=old_key)
        ciphertext = old_km.encrypt("rotation test")

        new_km = KeyManager(primary_key=new_key, old_key=old_key)
        assert new_km.decrypt(ciphertext) == "rotation test"


class TestEncryptedTextType:
    def test_process_bind_param_encrypts(self, key_manager):
        enc = EncryptedText()
        result = enc.process_bind_param("secret", None)
        assert result != "secret"
        assert result is not None

    def test_process_result_value_decrypts(self, key_manager):
        enc = EncryptedText()
        ciphertext = enc.process_bind_param("secret", None)
        plaintext = enc.process_result_value(ciphertext, None)
        assert plaintext == "secret"

    def test_bind_param_none_returns_none(self, key_manager):
        enc = EncryptedText()
        assert enc.process_bind_param(None, None) is None

    def test_result_value_none_returns_none(self, key_manager):
        enc = EncryptedText()
        assert enc.process_result_value(None, None) is None

    def test_no_key_manager_raises_runtime_error(self):
        set_encryption_key_manager(None)
        enc = EncryptedText()
        with pytest.raises(RuntimeError):
            enc.process_bind_param("value", None)
        # Restore for other tests
        set_encryption_key_manager(None)
