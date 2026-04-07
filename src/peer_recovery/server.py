"""FastMCP server for Peer Recovery."""
import logging
from contextlib import asynccontextmanager

from mcp.server.fastmcp import FastMCP
import redis.asyncio as redis
from sqlalchemy.ext.asyncio import AsyncSession

from peer_recovery.config import get_settings
from peer_recovery.db.engine import create_db_engine, create_session_factory
from peer_recovery.encryption.key_manager import KeyManager
from peer_recovery.encryption.encrypted_type import set_encryption_key_manager
from peer_recovery.auth.tokens import TokenManager
from peer_recovery.auth.totp import TOTPManager
from peer_recovery.compliance.audit_logger import AuditLogger
from peer_recovery.ai.interfaces import AIRegistry

# Import resources
from peer_recovery.resources.clients_resource import get_clients_resource
from peer_recovery.resources.sessions_resource import get_sessions_resource
from peer_recovery.resources.crisis_resource import get_crisis_resource
from peer_recovery.resources.training_resource import get_training_resource

# Import tools
from peer_recovery.tools import (
    voice_to_notes,
    crisis_triage,
    client_monitor,
    resource_match,
    ai_roleplay,
    export_notes,
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize settings
settings = get_settings()

# Create MCP server
mcp = FastMCP("Peer Recovery", "0.1.0")


class AppContext:
    """Application context for tool handlers."""

    def __init__(
        self,
        session_factory,
        redis_client,
        key_manager: KeyManager,
        token_manager: TokenManager,
        totp_manager: TOTPManager,
        audit_logger: AuditLogger,
        ai_registry: AIRegistry,
    ):
        self.session_factory = session_factory
        self.redis_client = redis_client
        self.key_manager = key_manager
        self.token_manager = token_manager
        self.totp_manager = totp_manager
        self.audit_logger = audit_logger
        self.ai_registry = ai_registry


# Global app context
app_context: AppContext = None  # type: ignore


@asynccontextmanager
async def lifespan():
    """Initialize and shutdown app resources."""
    global app_context

    logger.info("Initializing Peer Recovery MCP Server")

    # Create encryption key manager
    if not settings.encryption_key:
        raise ValueError("ENCRYPTION_KEY environment variable required")
    key_manager = KeyManager(
        primary_key=settings.encryption_key,
        old_key=settings.encryption_key_old,
    )
    set_encryption_key_manager(key_manager)

    # Create database engine and session factory
    engine = await create_db_engine(settings)
    session_factory = create_session_factory(engine)

    # Create Redis client
    redis_client = await redis.from_url(settings.redis_url)

    # Create token manager
    token_manager = TokenManager(settings)

    # Create TOTP manager
    totp_manager = TOTPManager(issuer=settings.totp_issuer)

    # Create audit logger
    audit_logger = AuditLogger(session_factory)

    # Create AI registry
    if settings.ai_backend == "mock":
        ai_registry = AIRegistry.build_mock_registry()
    else:
        # TODO: Implement Anthropic and HuggingFace backends
        ai_registry = AIRegistry.build_mock_registry()

    # Create app context
    app_context = AppContext(
        session_factory=session_factory,
        redis_client=redis_client,
        key_manager=key_manager,
        token_manager=token_manager,
        totp_manager=totp_manager,
        audit_logger=audit_logger,
        ai_registry=ai_registry,
    )

    logger.info("Peer Recovery MCP Server initialized")

    yield

    # Cleanup
    logger.info("Shutting down Peer Recovery MCP Server")
    await redis_client.close()
    await engine.dispose()


# Register tools with MCP
@mcp.tool()
async def voice_to_notes_tool(
    audio_path: str,
    session_id: str,
    client_id: str,
    session_type: str = "check-in",
    duration_minutes: int = 30,
) -> dict:
    """
    Convert voice recording to SOAP notes with billing code.

    Requires authentication and consent for client access.
    """
    return await voice_to_notes.voice_to_notes(
        request_state=mcp.request.state,
        session_factory=app_context.session_factory,
        audit_logger=app_context.audit_logger,
        ai_registry=app_context.ai_registry,
        audio_path=audio_path,
        session_id=session_id,
        client_id=client_id,
        session_type=session_type,
        duration_minutes=duration_minutes,
    )


@mcp.tool()
async def crisis_triage_tool(
    client_id: str,
    contact_text: str,
    peer_id: str,
) -> dict:
    """
    Assess crisis risk and determine escalation.

    Scores 1-10, escalates if >= 7 to supervisor.
    Requires authentication.
    """
    return await crisis_triage.crisis_triage(
        request_state=mcp.request.state,
        session_factory=app_context.session_factory,
        audit_logger=app_context.audit_logger,
        ai_registry=app_context.ai_registry,
        client_id=client_id,
        contact_text=contact_text,
        peer_id=peer_id,
    )


@mcp.tool()
async def client_monitor_tool(
    client_id: str,
) -> dict:
    """
    Monitor client progress and identify risk flags.

    Returns trend, risk_flags, milestones, recovery days.
    Requires authentication and consent.
    """
    return await client_monitor.client_monitor(
        request_state=mcp.request.state,
        session_factory=app_context.session_factory,
        audit_logger=app_context.audit_logger,
        client_id=client_id,
    )


@mcp.tool()
async def resource_match_tool(
    client_id: str,
    client_needs: list = None,
    location: str = None,
) -> dict:
    """
    Match client needs to available resources.

    Identifies barriers and provides contact info.
    Requires authentication and consent.
    """
    return await resource_match.resource_match(
        request_state=mcp.request.state,
        session_factory=app_context.session_factory,
        audit_logger=app_context.audit_logger,
        ai_registry=app_context.ai_registry,
        client_id=client_id,
        client_needs=client_needs,
        location=location,
    )


@mcp.tool()
async def ai_roleplay_tool(
    scenario: str,
    peer_wants: str,
    prompt_text: str,
) -> dict:
    """
    Practice peer recovery scenarios with AI-simulated responses.

    Provides quality feedback on peer specialist performance.
    """
    return await ai_roleplay.ai_roleplay(
        request_state=mcp.request.state,
        audit_logger=app_context.audit_logger,
        ai_registry=app_context.ai_registry,
        scenario=scenario,
        peer_wants=peer_wants,
        prompt_text=prompt_text,
    )


@mcp.tool()
async def export_notes_tool(
    client_id: str,
    format: str = "json",
    date_from: str = None,
    date_to: str = None,
) -> dict:
    """
    Export session notes as PDF, DOCX, or JSON.

    Requires supervisor role and export consent.
    """
    return await export_notes.export_notes(
        request_state=mcp.request.state,
        session_factory=app_context.session_factory,
        audit_logger=app_context.audit_logger,
        client_id=client_id,
        format=format,
    )


@mcp.resource("clients://{client_id}")
async def clients_resource(client_id: str) -> dict:
    """Read-only client information by ID."""
    return await get_clients_resource(
        uri=f"clients://{client_id}",
        session_factory=app_context.session_factory,
        audit_logger=app_context.audit_logger,
    )


@mcp.resource("sessions://{session_id}")
async def sessions_resource(session_id: str) -> dict:
    """Read-only recovery session by ID."""
    return await get_sessions_resource(
        uri=f"sessions://{session_id}",
        session_factory=app_context.session_factory,
        audit_logger=app_context.audit_logger,
    )


@mcp.resource("crisis://{crisis_id}")
async def crisis_resource(crisis_id: str) -> dict:
    """Read-only crisis log by ID."""
    return await get_crisis_resource(
        uri=f"crisis://{crisis_id}",
        session_factory=app_context.session_factory,
        audit_logger=app_context.audit_logger,
    )


@mcp.resource("training://{user_id}/{module_id}")
async def training_module_resource(user_id: str, module_id: str) -> dict:
    """Read-only training progress for a specific user module."""
    return await get_training_resource(
        uri=f"training://{user_id}/{module_id}",
        session_factory=app_context.session_factory,
        audit_logger=app_context.audit_logger,
    )


@mcp.resource("training://{user_id}")
async def training_user_resource(user_id: str) -> dict:
    """Read-only all training progress for a user."""
    return await get_training_resource(
        uri=f"training://{user_id}",
        session_factory=app_context.session_factory,
        audit_logger=app_context.audit_logger,
    )


@mcp.tool()
async def health_check() -> dict:
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "Peer Recovery MCP Server",
        "version": "0.1.0",
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "peer_recovery.server:mcp",
        host="0.0.0.0",
        port=settings.mcp_server_port,
        reload=settings.debug,
    )
