"""JWT token encoding/decoding using python-jose."""
from datetime import datetime, timedelta
from typing import Optional, Any
from uuid import uuid4

from jose import JWTError, jwt

from peer_recovery.config import Settings


class TokenManager:
    """Manage JWT access and refresh tokens."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.algorithm = settings.jwt_algorithm
        self.secret_key = settings.jwt_secret_key

    def create_access_token(
        self,
        subject: str,
        role: str,
        totp_verified: bool = True,
        expires_delta: Optional[timedelta] = None,
    ) -> tuple[str, str]:
        """
        Create JWT access token.

        Args:
            subject: User ID
            role: User role
            totp_verified: Whether 2FA has been verified
            expires_delta: Custom expiration time

        Returns:
            Tuple of (token, jti)
        """
        if expires_delta is None:
            expires_delta = timedelta(
                minutes=self.settings.jwt_access_token_expire_minutes
            )

        jti = str(uuid4())
        now = datetime.utcnow()
        expire = now + expires_delta

        to_encode = {
            "sub": subject,
            "role": role,
            "jti": jti,
            "2fa_verified": totp_verified,
            "exp": expire,
            "iat": now,
        }

        encoded_jwt = jwt.encode(
            to_encode,
            self.secret_key,
            algorithm=self.algorithm,
        )
        return encoded_jwt, jti

    def create_refresh_token(
        self,
        subject: str,
        expires_delta: Optional[timedelta] = None,
    ) -> tuple[str, str]:
        """
        Create JWT refresh token.

        Args:
            subject: User ID
            expires_delta: Custom expiration time

        Returns:
            Tuple of (token, jti)
        """
        if expires_delta is None:
            expires_delta = timedelta(
                days=self.settings.jwt_refresh_token_expire_days
            )

        jti = str(uuid4())
        now = datetime.utcnow()
        expire = now + expires_delta

        to_encode = {
            "sub": subject,
            "type": "refresh",
            "jti": jti,
            "exp": expire,
            "iat": now,
        }

        encoded_jwt = jwt.encode(
            to_encode,
            self.secret_key,
            algorithm=self.algorithm,
        )
        return encoded_jwt, jti

    def verify_token(self, token: str) -> Optional[dict[str, Any]]:
        """
        Verify and decode JWT token.

        Args:
            token: JWT token string

        Returns:
            Token claims dict or None if invalid
        """
        try:
            payload = jwt.decode(
                token,
                self.secret_key,
                algorithms=[self.algorithm],
            )
            return payload
        except JWTError:
            return None

    def get_token_expiry_seconds(self, token: str) -> Optional[int]:
        """Get remaining seconds until token expires."""
        payload = self.verify_token(token)
        if not payload:
            return None

        exp = payload.get("exp")
        if not exp:
            return None

        now = datetime.utcnow().timestamp()
        remaining = int(exp - now)
        return max(0, remaining)
