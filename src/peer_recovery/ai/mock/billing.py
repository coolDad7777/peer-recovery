"""Mock billing code suggester using decision tree."""


class MockBillingCodeSuggester:
    """Decision-tree based billing code suggestion."""

    # H-codes for peer recovery specialists per CMS
    # These are illustrative; actual codes may vary by state/payer
    BILLING_MATRIX = {
        "check-in": {
            15: "H0015",  # 15 min
            30: "H0015",  # 30 min
            45: "H0015",
            60: "H0015",
        },
        "crisis_intervention": {
            15: "H0031",  # Crisis intervention, 15-30 min
            30: "H0031",
            45: "H0032",  # Crisis intervention, 30+ min
            60: "H0032",
            90: "H0032",
        },
        "relapse_prevention": {
            15: "H0015",
            30: "H0015",
            45: "H0045",  # Intensive outpatient, 3+ contacts/week
            60: "H0045",
        },
        "family_session": {
            15: "H0015",
            30: "H0016",  # Family session, per hour
            45: "H0016",
            60: "H0016",
        },
    }

    async def suggest(self, session_type: str, duration_minutes: int) -> str:
        """
        Suggest billing code based on session type and duration.

        Args:
            session_type: Type of session
            duration_minutes: Session duration in minutes

        Returns:
            Suggested H-code
        """
        # Get the matrix for this session type
        matrix = self.BILLING_MATRIX.get(session_type, self.BILLING_MATRIX["check-in"])

        # Find the closest duration bracket
        best_code = "H0015"  # Default fallback
        for threshold in sorted(matrix.keys(), reverse=True):
            if duration_minutes >= threshold:
                best_code = matrix[threshold]
                break

        return best_code
