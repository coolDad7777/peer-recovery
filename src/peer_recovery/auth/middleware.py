"""ASGI JWT authentication middleware."""
from typing import Callable
import logging

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from peer_recovery.auth.tokens import TokenManager

logger = logging.getLogger(__name__)


class JWTAuthMiddleware(BaseHTTPMiddleware):
    """ASGI middleware for JWT token validation."""

    # Public endpoints that don't require authentication
    PUBLIC_PATHS = {
        "/health",
        "/auth/login",
        "/auth/register",
        "/auth/2fa/verify",
    }

    def __init__(self, app: Callable, token_manager: TokenManager, redis_client):
        super().__init__(app)
        self.token_manager = token_manager
        self.redis_client = redis_client

    async def dispatch(self, request: Request, call_next: Callable) -> JSONResponse:
        """Process request and validate JWT token."""
        # Skip auth for public paths
        if request.url.path in self.PUBLIC_PATHS:
            return await call_next(request)

        # Extract token from Authorization header
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return JSONResponse(
                {"error": "Missing or invalid Authorization header"},
                status_code=401,
            )

        token = auth_header[7:]  # Remove "Bearer " prefix

        # Verify token
        payload = self.token_manager.verify_token(token)
        if not payload:
            return JSONResponse(
                {"error": "Invalid or expired token"},
                status_code=401,
            )

        # Check if jti is in blocklist (logged out)
        jti = payload.get("jti")
        if jti:
            blocklist_key = f"blocklist:{jti}"
            if await self.redis_client.exists(blocklist_key):
                return JSONResponse(
                    {"error": "Token has been revoked"},
                    status_code=401,
                )

        # Attach user info to request state
        request.state.user_id = payload.get("sub")
        request.state.user_role = payload.get("role")
        request.state.token_jti = jti
        request.state.totp_verified = payload.get("2fa_verified", False)

        # Log successful auth
        logger.debug(
            f"User {request.state.user_id} authenticated",
            extra={"user_id": request.state.user_id},
        )

        return await call_next(request)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Simple rate limiting middleware using Redis."""

    def __init__(
        self,
        app: Callable,
        redis_client,
        requests_per_minute: int = 60,
    ):
        super().__init__(app)
        self.redis_client = redis_client
        self.requests_per_minute = requests_per_minute

    async def dispatch(self, request: Request, call_next: Callable):
        """Check rate limit before processing request."""
        # Rate limit key is based on user ID or IP
        user_id = getattr(request.state, "user_id", None)
        if user_id:
            key = f"ratelimit:{user_id}"
        else:
            ip = request.client.host if request.client else "unknown"
            key = f"ratelimit:{ip}"

        # Check and increment counter
        count = await self.redis_client.incr(key)
        if count == 1:
            await self.redis_client.expire(key, 60)

        if count > self.requests_per_minute:
            return JSONResponse(
                {"error": "Rate limit exceeded"},
                status_code=429,
            )

        return await call_next(request)


class AuditRequestMiddleware(BaseHTTPMiddleware):
    """Middleware to attach audit context to requests."""

    def __init__(self, app: Callable):
        super().__init__(app)

    async def dispatch(self, request: Request, call_next: Callable):
        """Attach audit info to request state."""
        request.state.ip_address = request.client.host if request.client else None
        request.state.user_agent = request.headers.get("user-agent")
        request.state.request_path = request.url.path
        request.state.request_method = request.method

        return await call_next(request)
