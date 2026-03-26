"""Tests for AuthService: registration, login, 2FA enrollment and verification."""
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from peer_recovery.services.auth_service import AuthService
from peer_recovery.auth.tokens import TokenManager
from peer_recovery.auth.totp import TOTPManager
from peer_recovery.compliance.audit_logger import AuditLogger
from peer_recovery.config import Settings


def make_settings():
    return Settings(
        database_url="sqlite+aiosqlite:///:memory:",
        redis_url="redis://localhost:6379/1",
        jwt_secret_key="test-secret-key-minimum-32-chars-long",
    )


@pytest.fixture
def auth_service(session_factory, audit_logger):
    settings = make_settings()
    return AuthService(
        session_factory=session_factory,
        token_manager=TokenManager(settings),
        totp_manager=TOTPManager(),
        audit_logger=audit_logger,
    )


# ---------------------------------------------------------------------------
# Password hashing
# ---------------------------------------------------------------------------

class TestPasswordHashing:
    def test_hash_is_different_from_plaintext(self):
        hashed = AuthService.hash_password("mypassword")
        assert hashed != "mypassword"

    def test_verify_correct_password_returns_true(self):
        hashed = AuthService.hash_password("correct")
        assert AuthService.verify_password("correct", hashed) is True

    def test_verify_wrong_password_returns_false(self):
        hashed = AuthService.hash_password("correct")
        assert AuthService.verify_password("wrong", hashed) is False

    def test_different_hashes_for_same_password(self):
        h1 = AuthService.hash_password("pass")
        h2 = AuthService.hash_password("pass")
        assert h1 != h2  # bcrypt uses random salt


# ---------------------------------------------------------------------------
# Registration
# ---------------------------------------------------------------------------

class TestRegisterUser:
    @pytest.mark.asyncio
    async def test_register_creates_user(self, auth_service, key_manager):
        user = await auth_service.register_user(
            username="newuser",
            email="new@example.com",
            password="securepassword",
        )
        assert user.id is not None
        assert user.username == "newuser"
        assert user.email == "new@example.com"
        assert user.is_active is True

    @pytest.mark.asyncio
    async def test_register_hashes_password(self, auth_service, key_manager):
        user = await auth_service.register_user(
            username="user2",
            email="user2@example.com",
            password="plaintext",
        )
        assert user.hashed_password != "plaintext"
        assert AuthService.verify_password("plaintext", user.hashed_password)

    @pytest.mark.asyncio
    async def test_register_default_role_is_peer(self, auth_service, key_manager):
        user = await auth_service.register_user(
            username="peeruser",
            email="peer@example.com",
            password="pass123",
        )
        assert user.role == "peer"

    @pytest.mark.asyncio
    async def test_register_custom_role(self, auth_service, key_manager):
        user = await auth_service.register_user(
            username="superuser",
            email="super@example.com",
            password="pass123",
            role="supervisor",
        )
        assert user.role == "supervisor"

    @pytest.mark.asyncio
    async def test_register_duplicate_username_raises(self, auth_service, key_manager):
        await auth_service.register_user(
            username="duplicate",
            email="dup1@example.com",
            password="pass",
        )
        with pytest.raises(ValueError, match="already exists"):
            await auth_service.register_user(
                username="duplicate",
                email="dup2@example.com",
                password="pass",
            )


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------

class TestLogin:
    @pytest.mark.asyncio
    async def test_login_valid_credentials_returns_tokens(self, auth_service, key_manager):
        await auth_service.register_user("loginuser", "login@test.com", "goodpass")
        access, refresh, needs_2fa = await auth_service.login("loginuser", "goodpass")
        assert isinstance(access, str)
        assert isinstance(refresh, str)
        assert needs_2fa is False  # 2FA not enrolled

    @pytest.mark.asyncio
    async def test_login_invalid_password_raises(self, auth_service, key_manager):
        await auth_service.register_user("user_bad", "bad@test.com", "correct")
        with pytest.raises(ValueError, match="Invalid username or password"):
            await auth_service.login("user_bad", "wrong")

    @pytest.mark.asyncio
    async def test_login_nonexistent_user_raises(self, auth_service, key_manager):
        with pytest.raises(ValueError, match="Invalid username or password"):
            await auth_service.login("ghost_user", "anypass")

    @pytest.mark.asyncio
    async def test_login_inactive_user_raises(self, auth_service, session_factory, key_manager):
        user = await auth_service.register_user("inactive_u", "inactive@test.com", "pass")
        # Deactivate user directly
        async with session_factory() as sess:
            from sqlalchemy import select
            from peer_recovery.db.models.user import PeerSpecialist
            result = await sess.execute(
                select(PeerSpecialist).where(PeerSpecialist.username == "inactive_u")
            )
            u = result.scalars().first()
            u.is_active = False
            await sess.commit()

        with pytest.raises(ValueError, match="inactive"):
            await auth_service.login("inactive_u", "pass")

    @pytest.mark.asyncio
    async def test_login_with_2fa_enrolled_returns_needs_2fa_true(self, auth_service, session_factory, key_manager):
        user = await auth_service.register_user("twofa_u", "twofa@test.com", "pass")
        # Manually enroll 2FA
        async with session_factory() as sess:
            u = await sess.get(__import__("peer_recovery.db.models.user", fromlist=["PeerSpecialist"]).PeerSpecialist, user.id)
            u.totp_secret = TOTPManager.generate_secret()
            u.totp_enrolled = True
            await sess.commit()

        _, _, needs_2fa = await auth_service.login("twofa_u", "pass")
        assert needs_2fa is True

    @pytest.mark.asyncio
    async def test_login_access_token_contains_user_id(self, auth_service, key_manager):
        settings = make_settings()
        tm = TokenManager(settings)
        user = await auth_service.register_user("tokencheck", "tok@test.com", "pass")
        # Create a separate AuthService with the same token manager to verify
        svc2 = AuthService(
            session_factory=auth_service.session_factory,
            token_manager=tm,
            totp_manager=TOTPManager(),
            audit_logger=auth_service.audit_logger,
        )
        # Use auth_service's token_manager directly
        access, _, _ = await auth_service.login("tokencheck", "pass")
        payload = auth_service.token_manager.verify_token(access)
        assert payload is not None
        assert payload["sub"] == user.id


# ---------------------------------------------------------------------------
# 2FA enrollment and confirmation
# ---------------------------------------------------------------------------

class TestTwoFactor:
    @pytest.mark.asyncio
    async def test_enroll_2fa_returns_provisioning_uri(self, auth_service, key_manager):
        user = await auth_service.register_user("enroll_u", "enroll@test.com", "pass")
        uri = await auth_service.enroll_2fa(user.id)
        assert "otpauth://" in uri
        assert "enroll_u" in uri

    @pytest.mark.asyncio
    async def test_enroll_2fa_nonexistent_user_raises(self, auth_service, key_manager):
        with pytest.raises(ValueError, match="not found"):
            await auth_service.enroll_2fa("00000000-0000-0000-0000-000000000000")

    @pytest.mark.asyncio
    async def test_confirm_2fa_with_valid_token_succeeds(self, auth_service, session_factory, key_manager):
        user = await auth_service.register_user("confirm_u", "confirm@test.com", "pass")
        await auth_service.enroll_2fa(user.id)

        # Get the stored secret and generate a valid token
        async with session_factory() as sess:
            from peer_recovery.db.models.user import PeerSpecialist
            u = await sess.get(PeerSpecialist, user.id)
            secret = u.totp_secret

        token = TOTPManager.get_current_token(secret)
        result = await auth_service.confirm_2fa(user.id, token)
        assert result is True

    @pytest.mark.asyncio
    async def test_confirm_2fa_with_invalid_token_raises(self, auth_service, key_manager):
        user = await auth_service.register_user("badtoken_u", "badtok@test.com", "pass")
        await auth_service.enroll_2fa(user.id)
        with pytest.raises(ValueError, match="Invalid TOTP token"):
            await auth_service.confirm_2fa(user.id, "000000")

    @pytest.mark.asyncio
    async def test_verify_2fa_token_returns_confirmed_tokens(self, auth_service, session_factory, key_manager):
        user = await auth_service.register_user("verify_u", "verify@test.com", "pass")
        await auth_service.enroll_2fa(user.id)

        async with session_factory() as sess:
            from peer_recovery.db.models.user import PeerSpecialist
            u = await sess.get(PeerSpecialist, user.id)
            secret = u.totp_secret

        token = TOTPManager.get_current_token(secret)
        access, refresh = await auth_service.verify_2fa_token(user.id, token)
        assert isinstance(access, str)
        assert isinstance(refresh, str)

        # Verify the access token has 2fa_verified=True
        payload = auth_service.token_manager.verify_token(access)
        assert payload["2fa_verified"] is True
