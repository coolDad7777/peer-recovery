"""AI provider interfaces and registry."""
from typing import Protocol, Optional, Dict, Any
from dataclasses import dataclass


@dataclass
class SentimentAnalysisResult:
    """Result of sentiment analysis."""

    sentiment: str  # positive, negative, neutral
    risk_score: int  # 1-10
    flags: list[str]  # warning flags like "suicidal", "self_harm"


@dataclass
class SOAPNote:
    """Structured clinical note."""

    subjective: str  # Patient reported
    objective: str  # Observations
    assessment: str  # Clinical assessment
    plan: str  # Treatment plan


@dataclass
class ResourceMatch:
    """Matched resource recommendation."""

    name: str
    resource_type: str
    location: str
    zipcode: Optional[str]
    phone: Optional[str]
    availability: Optional[str]
    match_score: float  # 0-1


@dataclass
class RoleplayFeedback:
    """Roleplay simulation feedback."""

    response: str
    quality_score: float  # 0-1
    feedback: str


class SentimentAnalyzer(Protocol):
    """Interface for sentiment analysis."""

    async def analyze(self, text: str) -> SentimentAnalysisResult:
        """Analyze text sentiment and extract risk factors."""
        ...


class SOAPNoteGenerator(Protocol):
    """Interface for SOAP note generation."""

    async def generate(self, transcript: str, session_type: str) -> SOAPNote:
        """Generate SOAP note from session transcript."""
        ...


class BillingCodeSuggester(Protocol):
    """Interface for billing code suggestion."""

    async def suggest(self, session_type: str, duration_minutes: int) -> str:
        """Suggest appropriate billing code."""
        ...


class ResourceMatcher(Protocol):
    """Interface for resource matching."""

    async def match(
        self,
        client_needs: list[str],
        location: str,
        resources: list[Dict[str, Any]],
    ) -> list[ResourceMatch]:
        """Match client needs to available resources."""
        ...


class RoleplaySimulator(Protocol):
    """Interface for roleplay simulation."""

    async def simulate(
        self,
        scenario: str,
        peer_prompt: str,
    ) -> RoleplayFeedback:
        """Simulate a peer recovery roleplay scenario."""
        ...


class AIRegistry:
    """Registry for AI providers."""

    def __init__(
        self,
        sentiment_analyzer: SentimentAnalyzer,
        soap_generator: SOAPNoteGenerator,
        billing_suggester: BillingCodeSuggester,
        resource_matcher: ResourceMatcher,
        roleplay_simulator: RoleplaySimulator,
    ):
        self.sentiment_analyzer = sentiment_analyzer
        self.soap_generator = soap_generator
        self.billing_suggester = billing_suggester
        self.resource_matcher = resource_matcher
        self.roleplay_simulator = roleplay_simulator

    @staticmethod
    def build_mock_registry() -> "AIRegistry":
        """Build registry with mock implementations."""
        from peer_recovery.ai.mock.sentiment import MockSentimentAnalyzer
        from peer_recovery.ai.mock.soap_notes import MockSOAPNoteGenerator
        from peer_recovery.ai.mock.billing import MockBillingCodeSuggester
        from peer_recovery.ai.mock.resource_match import MockResourceMatcher
        from peer_recovery.ai.mock.roleplay import MockRoleplaySimulator

        return AIRegistry(
            sentiment_analyzer=MockSentimentAnalyzer(),
            soap_generator=MockSOAPNoteGenerator(),
            billing_suggester=MockBillingCodeSuggester(),
            resource_matcher=MockResourceMatcher(),
            roleplay_simulator=MockRoleplaySimulator(),
        )
