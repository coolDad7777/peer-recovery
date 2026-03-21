"""Mock roleplay simulator using canned scenarios."""
from peer_recovery.ai.interfaces import RoleplayFeedback


class MockRoleplaySimulator:
    """Canned scenario roleplay simulator."""

    SCENARIOS = {
        "coping_with_cravings": {
            "response": "I understand cravings are really challenging. Let's work through this together. What does your craving feel like right now? We can talk about your triggers and what coping strategies have worked in the past.",
            "quality_score": 0.85,
            "feedback": "Good empathetic response. Consider being more specific about coping techniques.",
        },
        "handling_conflict": {
            "response": "It's okay to feel upset. Let's step back and think about what happened. What do you think the other person's perspective might be? We can work on communication skills that might help.",
            "quality_score": 0.78,
            "feedback": "Good de-escalation. Could strengthen by validating emotions more explicitly.",
        },
        "family_reconciliation": {
            "response": "I hear that family relationships are important to you and also sometimes difficult. Let's talk about what you'd like to happen. What would be a realistic first step toward healing?",
            "quality_score": 0.82,
            "feedback": "Strong use of open-ended questions. Good balance of support and action planning.",
        },
        "relapse_risk": {
            "response": "I'm glad you're sharing this with me. Recognizing risk is an important part of recovery. Let's make a plan together. What supports do you need right now? Who can you reach out to?",
            "quality_score": 0.9,
            "feedback": "Excellent response. Strong on validation, support, and concrete action steps.",
        },
        "medication_concerns": {
            "response": "Your concerns about medication are valid and worth discussing with your prescriber. I can help you prepare questions to ask them. What specifically are you worried about?",
            "quality_score": 0.8,
            "feedback": "Good boundary-setting while remaining supportive. Appropriate referral to provider.",
        },
    }

    async def simulate(
        self,
        scenario: str,
        peer_prompt: str,
    ) -> RoleplayFeedback:
        """
        Simulate a peer recovery roleplay scenario.

        Args:
            scenario: Scenario type (coping_with_cravings, handling_conflict, etc)
            peer_prompt: What the peer specialist would say

        Returns:
            Simulated client response and quality feedback
        """
        template = self.SCENARIOS.get(
            scenario,
            self.SCENARIOS["coping_with_cravings"],
        )

        # Simple quality assessment: longer, open-ended prompts score higher
        words = peer_prompt.split()
        has_question = "?" in peer_prompt
        base_score = 0.7

        if len(words) > 20:
            base_score += 0.1
        if has_question:
            base_score += 0.15

        quality_score = min(1.0, base_score)

        return RoleplayFeedback(
            response=template["response"],
            quality_score=quality_score,
            feedback=template["feedback"],
        )
