"""MCP tool: ai_roleplay — Peer specialist roleplay scenarios."""
from peer_recovery.auth.dependencies import require_auth


async def ai_roleplay(
    request_state,
    audit_logger,
    ai_registry,
    scenario: str,
    peer_wants: str,
    prompt_text: str,
) -> dict:
    """
    Simulate a peer recovery roleplay scenario.

    This tool allows peer specialists to practice handling difficult situations
    with AI-simulated client responses and quality feedback.

    Args:
        request_state: Request state with user_id
        audit_logger: Audit logger
        ai_registry: AI provider registry
        scenario: Scenario type (coping_with_cravings, handling_conflict, etc)
        peer_wants: What the peer wants to accomplish
        prompt_text: What the peer would say to the client

    Returns:
        Dict with simulated_response, quality_score, feedback
    """
    user_id = require_auth(request_state)

    # Simulate the roleplay
    roleplay_result = await ai_registry.roleplay_simulator.simulate(
        scenario=scenario,
        peer_prompt=prompt_text,
    )

    # Audit logging
    await audit_logger.log_create(
        resource_type="roleplay_simulation",
        actor_id=user_id,
        actor_role=request_state.user_role,
        detail={
            "scenario": scenario,
            "peer_wants": peer_wants,
            "quality_score": roleplay_result.quality_score,
        },
    )

    return {
        "scenario": scenario,
        "simulated_response": roleplay_result.response,
        "quality_score": roleplay_result.quality_score,
        "feedback": roleplay_result.feedback,
        "peer_input": prompt_text,
    }
