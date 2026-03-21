"""Two-factor authentication via TOTP."""
import pyotp


class TOTPManager:
    """Manage TOTP-based 2FA."""

    def __init__(self, issuer: str = "Peer Recovery"):
        self.issuer = issuer

    @staticmethod
    def generate_secret() -> str:
        """Generate a new TOTP secret."""
        return pyotp.random_base32()

    def get_provisioning_uri(
        self,
        secret: str,
        username: str,
        issuer: str | None = None,
    ) -> str:
        """
        Get the QR code provisioning URI.

        Args:
            secret: TOTP secret
            username: User's username
            issuer: Optional issuer name override

        Returns:
            Provisioning URI (used to generate QR code)
        """
        if issuer is None:
            issuer = self.issuer

        totp = pyotp.TOTP(secret)
        return totp.provisioning_uri(
            name=username,
            issuer_name=issuer,
        )

    @staticmethod
    def verify_token(secret: str, token: str, window: int = 1) -> bool:
        """
        Verify a TOTP token.

        Args:
            secret: TOTP secret
            token: 6-digit token from authenticator
            window: Number of 30-second windows to check (±window)

        Returns:
            True if token is valid
        """
        totp = pyotp.TOTP(secret)
        return totp.verify(token, valid_window=window)

    @staticmethod
    def get_current_token(secret: str) -> str:
        """Get current TOTP token (for testing only)."""
        totp = pyotp.TOTP(secret)
        return totp.now()
