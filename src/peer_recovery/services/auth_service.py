"""Authentication service for login, registration, and 2FA."""
from typing import Optional
from uuid import uuid4

from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from peer_recovery.auth.tokens import TokenManager
from peer_recovery.auth.totp import TOTPManager
from peer_recovery.auth.rbac import Role
from peer_recovery.db.models.user import PeerSpecialist
from peer_recovery.compliance.audit_logger import AuditLogger

# Password hashing context
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class AuthService:
    """Handle authentication operations."""

    def __init__(
        self,
        session_factory,
        token_manager: TokenManager,
        totp_manager: TOTPManager,
        audit_logger: AuditLogger,
    ):
        self.session_factory = session_factory
        self.token_manager = token_manager
        self.totp_manager = totp_manager
        self.audit_logger = audit_logger

    @staticmethod
    def hash_password(password: str) -> str:
        """Hash a password."""
        return pwd_context.hash(password)

    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        """Verify a password against its hash."""
        return pwd_context.verify(plain_password, hashed_password)

    async def register_user(
        self,
        username: str,
        email: str,
        password: str,
        role: str = "peer",
        ip_address: Optional[str] = None,
    ) -> PeerSpecialist:
        """
        Register a new user.

        Args:
            username: Unique username
            email: Email address
            password: Plain text password
            role: User role (peer|supervisor|administrator)
            ip_address: IP address for audit logging

        Returns:
            Created PeerSpecialist

        Raises:
            ValueError: If username already exists
        """
        async with self.session_factory() as session:
            # Check if username exists
            existing = await session.execute(
                select(PeerSpecialist).where(
                    PeerSpecialist.username == username
                )
            )
            if existing.scalars().first():
                raise ValueError(f"Username {username} already exists")

            # Create user
            user = PeerSpecialist(
                id=str(uuid4()),
                username=username,
                email=email,
                hashed_password=self.hash_password(password),
                role=role,
                is_active=True,
            )
            session.add(user)
            await session.commit()
            await session.refresh(user)

            # Audit log
            await self.audit_logger.log_create(
                resource_type="user",
                resource_id=user.id,
                actor_role="system",
                ip_address=ip_address,
            )

            return user

    async def login(
        self,
        username: str,
        password: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> tuple[str, str, bool]:
        """
        Authenticate user and return tokens.

        Args:
            username: Username
            password: Password
            ip_address: IP for audit logging
            user_agent: User agent for audit logging

        Returns:
            Tuple of (access_token, refresh_token, needs_2fa)

        Raises:
            ValueError: If credentials invalid
        """
        async with self.session_factory() as session:
            # Find user
            result = await session.execute(
                select(PeerSpecialist).where(
                    PeerSpecialist.username == username
                )
            )
            user = result.scalars().first()

            if not user or not self.verify_password(password, user.hashed_password):
                # Audit failed login (actor_id is None when user not found to avoid
                # storing a non-UUID username in a UUID FK column)
                await self.audit_logger.log_login(
                    actor_id=user.id if user else None,
                    actor_role=user.role if user else "unknown",
                    outcome="failure",
                    ip_address=ip_address,
                    user_agent=user_agent,
                    detail={"reason": "invalid_credentials"},
                )
                raise ValueError("Invalid username or password")

            if not user.is_active:
                # Audit failed login
                await self.audit_logger.log_login(
                    actor_id=user.id,
                    actor_role=user.role,
                    outcome="failure",
                    ip_address=ip_address,
                    user_agent=user_agent,
                    detail={"reason": "inactive_user"},
                )
                raise ValueError("User account is inactive")

            # Check if 2FA is required and enrolled
            needs_2fa = user.totp_enrolled

            # Create access token (with 2fa_verified=False if needed)
            access_token, _ = self.token_manager.create_access_token(
                subject=user.id,
                role=user.role,
                totp_verified=not needs_2fa,
            )

            # Create refresh token
            refresh_token, _ = self.token_manager.create_refresh_token(
                subject=user.id
            )

            # Audit successful login
            await self.audit_logger.log_login(
                actor_id=user.id,
                actor_role=user.role,
                outcome="success",
                ip_address=ip_address,
                user_agent=user_agent,
            )

            return access_token, refresh_token, needs_2fa

    async def enroll_2fa(
        self,
        user_id: str,
    ) -> str:
        """
        Start 2FA enrollment and return provisioning URI.

        Args:
            user_id: User ID

        Returns:
            QR code provisioning URI
        """
        async with self.session_factory() as session:
            # Get user
            user = await session.get(PeerSpecialist, user_id)
            if not user:
                raise ValueError(f"User {user_id} not found")

            # Generate secret
            secret = self.totp_manager.generate_secret()

            # Store temporarily (without marking as enrolled)
            user.totp_secret = secret
            await session.commit()

            # Return provisioning URI
            uri = self.totp_manager.get_provisioning_uri(
                secret=secret,
                username=user.username,
            )
            return uri

    async def confirm_2fa(
        self,
        user_id: str,
        token: str,
    ) -> bool:
        """
        Confirm 2FA enrollment with a valid token.

        Args:
            user_id: User ID
            token: 6-digit TOTP token

        Returns:
            True if enrollment successful

        Raises:
            ValueError: If token invalid or user not found
        """
        async with self.session_factory() as session:
            # Get user
            user = await session.get(PeerSpecialist, user_id)
            if not user:
                raise ValueError(f"User {user_id} not found")

            if not user.totp_secret:
                raise ValueError("No 2FA secret configured")

            # Verify token
            if not self.totp_manager.verify_token(user.totp_secret, token):
                raise ValueError("Invalid TOTP token")

            # Mark as enrolled
            user.totp_enrolled = True
            await session.commit()

            return True

    async def verify_2fa_token(
        self,
        user_id: str,
        token: str,
    ) -> tuple[str, str]:
        """
        Verify a 2FA token and return confirmed tokens.

        Args:
            user_id: User ID
            token: 6-digit TOTP token

        Returns:
            Tuple of (access_token, refresh_token)

        Raises:
            ValueError: If token invalid
        """
        async with self.session_factory() as session:
            # Get user
            user = await session.get(PeerSpecialist, user_id)
            if not user:
                raise ValueError(f"User {user_id} not found")

            if not user.totp_secret:
                raise ValueError("2FA not enabled for user")

            # Verify token
            if not self.totp_manager.verify_token(user.totp_secret, token):
                raise ValueError("Invalid TOTP token")

            # Create confirmed tokens
            access_token, _ = self.token_manager.create_access_token(
                subject=user.id,
                role=user.role,
                totp_verified=True,
            )
            refresh_token, _ = self.token_manager.create_refresh_token(
                subject=user.id
            )

            return access_token, refresh_token
