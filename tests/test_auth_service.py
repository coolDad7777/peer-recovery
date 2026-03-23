"""Tests for authentication service."""
import pytest

from peer_recovery.services.auth_service import AuthService
from peer_recovery.auth.tokens import TokenManager
from peer_recovery.auth.totp import TOTPManager
from peer_recovery.config import Settings


@pytest.fixture
def auth_service(session_factory, audit_logger):
    settings = Settings(jwt_secret_key="test-secret-key-that-is-long-enough-ok")
    return AuthService(
        session_factory=session_factory,
        token_manager=TokenManager(settings),
        totp_manager=TOTPManager(),
        audit_logger=audit_logger,
    )


class TestHashPassword:
    def test_hash_password_differs_from_plain(self):
        hashed = AuthService.hash_password("mysecretpass")
        assert hashed != "mysecretpass"

    def test_verify_password_correct(self):
        hashed = AuthService.hash_password("mysecretpass")
        assert AuthService.verify_password("mysecretpass", hashed) is True

    def test_verify_password_wrong(self):
        hashed = AuthService.hash_password("mysecretpass")
        assert AuthService.verify_password("wrongpass", hashed) is False

    def test_unique_hash_same_password(self):
        h1 = AuthService.hash_password("same")
        h2 = AuthService.hash_password("same")
        assert h1 != h2  # bcrypt uses random salt


class TestRegisterUser:
    @pytest.mark.asyncio
    async def test_register_creates_user(self, auth_service, key_manager):
        user = await auth_service.register_user(
            username="newuser",
            email="newuser@test.com",
            password="securepass123",
            role="peer",
        )
        assert user.id is not None
        assert user.username == "newuser"
        assert user.role == "peer"
        assert user.is_active is True

    @pytest.mark.asyncio
    async def test_register_hashes_password(self, auth_service, key_manager):
        user = await auth_service.register_user(
            username="hashtest",
            email="hash@test.com",
            password="plainpassword",
        )
        assert user.hashed_password != "plainpassword"
        assert AuthService.verify_password("plainpassword", user.hashed_password)

    @pytest.mark.asyncio
    async def test_register_duplicate_username_raises(self, auth_service, key_manager):
        await auth_service.register_user(
            username="dupuser",
            email="dup@test.com",
            password="pass123",
        )
        with pytest.raises(ValueError, match="already exists"):
            await auth_service.register_user(
                username="dupuser",
                email="other@test.com",
                password="pass456",
            )


class TestLogin:
    @pytest.mark.asyncio
    async def test_login_success(self, auth_service, key_manager):
        await auth_service.register_user("loginuser", "login@test.com", "testpass")
        access, refresh, needs_2fa = await auth_service.login("loginuser", "testpass")
        assert access
        assert refresh
        assert needs_2fa is False  # No TOTP enrolled

    @pytest.mark.asyncio
    async def test_login_invalid_password_raises(self, auth_service, key_manager):
        await auth_service.register_user("badpassuser", "bad@test.com", "correctpass")
        with pytest.raises(ValueError, match="Invalid username or password"):
            await auth_service.login("badpassuser", "wrongpass")

    @pytest.mark.asyncio
    async def test_login_nonexistent_user_raises(self, auth_service, key_manager):
        with pytest.raises(ValueError, match="Invalid username or password"):
            await auth_service.login("doesnotexist", "anypass")

    @pytest.mark.asyncio
    async def test_login_returns_valid_jwt(self, auth_service, key_manager):
        await auth_service.register_user("jwtuser", "jwt@test.com", "jwtpass")
        access, refresh, _ = await auth_service.login("jwtuser", "jwtpass")

        settings = Settings(jwt_secret_key="test-secret-key-that-is-long-enough-ok")
        tm = TokenManager(settings)
        payload = tm.verify_token(access)
        assert payload is not None
        assert payload["role"] == "peer"


class TestTwoFactor:
    @pytest.mark.asyncio
    async def test_enroll_2fa_returns_uri(self, auth_service, key_manager, session_factory):
        user = await auth_service.register_user("2fauser", "2fa@test.com", "pass123")
        uri = await auth_service.enroll_2fa(user.id)
        assert uri.startswith("otpauth://totp/")

    @pytest.mark.asyncio
    async def test_confirm_2fa_with_valid_token(self, auth_service, key_manager, session_factory):
        from peer_recovery.auth.totp import TOTPManager

        user = await auth_service.register_user("confirm2fa", "c2fa@test.com", "pass")
        await auth_service.enroll_2fa(user.id)

        # Get the stored secret from DB
        from sqlalchemy import select
        from peer_recovery.db.models.user import PeerSpecialist

        async with session_factory() as s:
            result = await s.execute(
                select(PeerSpecialist).where(PeerSpecialist.id == user.id)
            )
            db_user = result.scalars().first()
            secret = db_user.totp_secret

        totp_manager = TOTPManager()
        token = totp_manager.get_current_token(secret)
        result = await auth_service.confirm_2fa(user.id, token)
        assert result is True

    @pytest.mark.asyncio
    async def test_confirm_2fa_invalid_token_raises(self, auth_service, key_manager):
        user = await auth_service.register_user("invalid2fa", "inv@test.com", "pass")
        await auth_service.enroll_2fa(user.id)
        with pytest.raises(ValueError, match="Invalid TOTP token"):
            await auth_service.confirm_2fa(user.id, "000000")

    @pytest.mark.asyncio
    async def test_confirm_2fa_user_not_found_raises(self, auth_service, key_manager):
        with pytest.raises(ValueError, match="not found"):
            await auth_service.confirm_2fa("nonexistent-id", "123456")
