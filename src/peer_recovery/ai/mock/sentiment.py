"""Mock sentiment analyzer using keyword-based risk scoring."""
from peer_recovery.ai.interfaces import SentimentAnalysisResult


class MockSentimentAnalyzer:
    """Keyword-based sentiment analyzer (deterministic for testing)."""

    # Risk keywords with multipliers
    HIGH_RISK_KEYWORDS = {
        "suicidal": 5,
        "want to die": 5,
        "kill myself": 5,
        "end my life": 5,
        "no reason to live": 5,
        "hopeless": 3,
        "worthless": 3,
        "self harm": 4,
        "cut myself": 4,
        "hurt myself": 4,
        "overdose": 4,
        "substance": 2,
        "relapse": 3,
        "craving": 2,
        "using again": 4,
    }

    POSITIVE_KEYWORDS = {
        "better": -1,
        "improved": -1,
        "grateful": -1,
        "hopeful": -1,
        "progress": -1,
        "good": -1,
        "well": -1,
        "recovering": -2,
        "sober": -2,
        "clean": -2,
    }

    async def analyze(self, text: str) -> SentimentAnalysisResult:
        """
        Analyze text for sentiment and risk factors.

        Returns risk_score 1-10, identifies flags, determines sentiment.
        """
        text_lower = text.lower()

        # Count risk indicators
        risk_score = 5  # Base neutral score
        flags = []

        # Check high-risk keywords
        for keyword, multiplier in self.HIGH_RISK_KEYWORDS.items():
            if keyword in text_lower:
                risk_score += multiplier
                if keyword not in [f.lower() for f in flags]:
                    flags.append(keyword)

        # Check positive keywords
        for keyword, multiplier in self.POSITIVE_KEYWORDS.items():
            if keyword in text_lower:
                risk_score += multiplier

        # Clamp to 1-10
        risk_score = max(1, min(10, risk_score))

        # Determine sentiment
        if risk_score <= 3:
            sentiment = "positive"
        elif risk_score <= 5:
            sentiment = "neutral"
        else:
            sentiment = "negative"

        return SentimentAnalysisResult(
            sentiment=sentiment,
            risk_score=risk_score,
            flags=flags,
        )
