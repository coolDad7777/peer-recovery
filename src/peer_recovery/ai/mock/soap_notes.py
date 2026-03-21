"""Mock SOAP note generator using templates."""
from peer_recovery.ai.interfaces import SOAPNote


class MockSOAPNoteGenerator:
    """Template-based SOAP note generation."""

    TEMPLATES = {
        "check-in": {
            "subjective": "Client reported current status and recent activities. Discussed challenges and support systems.",
            "objective": "Client engaged appropriately. Speech coherent and goal-directed. Mood and affect appropriate to content.",
            "assessment": "Client demonstrates continued engagement in recovery process. Coping strategies in place.",
            "plan": "Continue weekly check-ins. Monitor for signs of relapse. Reinforce peer support participation.",
        },
        "crisis_intervention": {
            "subjective": "Client presented in acute distress. Expressed suicidal/homicidal ideation. Discussed triggers and coping.",
            "objective": "Client tearful, tearful affect. Expressed hopelessness. Acknowledged safety planning.",
            "assessment": "Acute crisis with elevated suicide/homicide risk. Requires close monitoring.",
            "plan": "Immediate safety planning. Crisis hotline numbers provided. Follow-up within 24 hours. Consider inpatient referral.",
        },
        "relapse_prevention": {
            "subjective": "Client discussed triggers and relapse warning signs. Reviewed high-risk situations.",
            "objective": "Client engaged in discussion. Demonstrated understanding of relapse prevention concepts.",
            "assessment": "Client demonstrates commitment to relapse prevention. Adequate coping skills identified.",
            "plan": "Continue relapse prevention work. Increase peer support. Implement structured daily schedule.",
        },
        "family_session": {
            "subjective": "Client and family member(s) discussed relationship dynamics and recovery impact.",
            "objective": "Family engaged appropriately. Good communication observed between participants.",
            "assessment": "Family members supportive of recovery. Some relationship challenges identified.",
            "plan": "Recommend family therapy. Continue peer support. Address identified relationship issues.",
        },
    }

    async def generate(self, transcript: str, session_type: str) -> SOAPNote:
        """
        Generate SOAP note from session transcript.

        For mock, uses template based on session type and customizes slightly
        based on transcript content.
        """
        template = self.TEMPLATES.get(
            session_type,
            self.TEMPLATES["check-in"],
        )

        # Simple customization: if transcript mentions crisis keywords, use crisis template
        if any(
            word in transcript.lower()
            for word in ["suicide", "homicide", "crisis", "emergency"]
        ):
            template = self.TEMPLATES["crisis_intervention"]

        return SOAPNote(
            subjective=template["subjective"],
            objective=template["objective"],
            assessment=template["assessment"],
            plan=template["plan"],
        )
