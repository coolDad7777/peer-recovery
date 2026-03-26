"""Tests for AI mock implementations: sentiment, SOAP, billing, resource match."""
import pytest

from peer_recovery.ai.mock.sentiment import MockSentimentAnalyzer
from peer_recovery.ai.mock.soap_notes import MockSOAPNoteGenerator
from peer_recovery.ai.mock.billing import MockBillingCodeSuggester
from peer_recovery.ai.mock.resource_match import MockResourceMatcher
from peer_recovery.ai.interfaces import AIRegistry


# ---------------------------------------------------------------------------
# MockSentimentAnalyzer
# ---------------------------------------------------------------------------

class TestMockSentimentAnalyzer:
    @pytest.mark.asyncio
    async def test_neutral_text_gives_mid_score(self):
        analyzer = MockSentimentAnalyzer()
        result = await analyzer.analyze("I went to the store today.")
        assert 3 <= result.risk_score <= 7

    @pytest.mark.asyncio
    async def test_suicidal_text_gives_high_score(self):
        analyzer = MockSentimentAnalyzer()
        result = await analyzer.analyze("I feel suicidal and want to die.")
        assert result.risk_score >= 8
        assert result.sentiment == "negative"

    @pytest.mark.asyncio
    async def test_positive_recovery_text_lowers_score(self):
        analyzer = MockSentimentAnalyzer()
        result = await analyzer.analyze("I feel hopeful and I am sober and recovering well.")
        assert result.risk_score <= 4
        assert result.sentiment in ("positive", "neutral")

    @pytest.mark.asyncio
    async def test_relapse_text_increases_score(self):
        analyzer = MockSentimentAnalyzer()
        result = await analyzer.analyze("I had a relapse and I'm using again.")
        assert result.risk_score > 5

    @pytest.mark.asyncio
    async def test_flags_populated_for_high_risk(self):
        analyzer = MockSentimentAnalyzer()
        result = await analyzer.analyze("I want to overdose.")
        assert len(result.flags) > 0
        assert any("overdose" in f for f in result.flags)

    @pytest.mark.asyncio
    async def test_no_flags_for_benign_text(self):
        analyzer = MockSentimentAnalyzer()
        result = await analyzer.analyze("Had a good week, feeling better.")
        assert result.flags == []

    @pytest.mark.asyncio
    async def test_risk_score_clamped_to_1_10(self):
        analyzer = MockSentimentAnalyzer()
        # Stack many high-risk keywords
        text = "suicidal want to die kill myself overdose self harm hurt myself relapse using again hopeless worthless"
        result = await analyzer.analyze(text)
        assert 1 <= result.risk_score <= 10

    @pytest.mark.asyncio
    async def test_sentiment_classification(self):
        analyzer = MockSentimentAnalyzer()
        low = await analyzer.analyze("I am sober, clean, recovering well.")
        assert low.sentiment == "positive"

        high = await analyzer.analyze("I want to kill myself.")
        assert high.sentiment == "negative"

    @pytest.mark.asyncio
    async def test_empty_string_returns_neutral(self):
        analyzer = MockSentimentAnalyzer()
        result = await analyzer.analyze("")
        assert result.risk_score == 5
        assert result.sentiment == "neutral"


# ---------------------------------------------------------------------------
# MockSOAPNoteGenerator
# ---------------------------------------------------------------------------

class TestMockSOAPNoteGenerator:
    @pytest.mark.asyncio
    async def test_check_in_returns_all_fields(self):
        gen = MockSOAPNoteGenerator()
        note = await gen.generate("Client seems okay.", "check-in")
        assert note.subjective
        assert note.objective
        assert note.assessment
        assert note.plan

    @pytest.mark.asyncio
    async def test_unknown_session_type_falls_back_to_check_in(self):
        gen = MockSOAPNoteGenerator()
        note = await gen.generate("Routine call.", "unknown_type")
        # Should not raise; returns check-in template
        assert note.subjective

    @pytest.mark.asyncio
    async def test_crisis_keyword_triggers_crisis_template(self):
        gen = MockSOAPNoteGenerator()
        note = await gen.generate("Client is in crisis and suicidal.", "check-in")
        # Crisis template has specific content
        assert "crisis" in note.subjective.lower() or "distress" in note.subjective.lower()

    @pytest.mark.asyncio
    async def test_family_session_type(self):
        gen = MockSOAPNoteGenerator()
        note = await gen.generate("Family engaged well.", "family_session")
        assert "family" in note.subjective.lower() or "family" in note.plan.lower()

    @pytest.mark.asyncio
    async def test_relapse_prevention_type(self):
        gen = MockSOAPNoteGenerator()
        note = await gen.generate("Reviewed triggers.", "relapse_prevention")
        assert note.plan  # Non-empty plan


# ---------------------------------------------------------------------------
# MockBillingCodeSuggester
# ---------------------------------------------------------------------------

class TestMockBillingCodeSuggester:
    @pytest.mark.asyncio
    async def test_check_in_returns_h0015(self):
        suggester = MockBillingCodeSuggester()
        code = await suggester.suggest("check-in", 30)
        assert code == "H0015"

    @pytest.mark.asyncio
    async def test_crisis_short_returns_h0031(self):
        suggester = MockBillingCodeSuggester()
        code = await suggester.suggest("crisis_intervention", 20)
        assert code == "H0031"

    @pytest.mark.asyncio
    async def test_crisis_long_returns_h0032(self):
        suggester = MockBillingCodeSuggester()
        code = await suggester.suggest("crisis_intervention", 60)
        assert code == "H0032"

    @pytest.mark.asyncio
    async def test_family_session_60_min_returns_h0016(self):
        suggester = MockBillingCodeSuggester()
        code = await suggester.suggest("family_session", 60)
        assert code == "H0016"

    @pytest.mark.asyncio
    async def test_unknown_session_type_returns_default(self):
        suggester = MockBillingCodeSuggester()
        code = await suggester.suggest("unknown_type", 30)
        # Falls back to check-in matrix -> H0015
        assert code == "H0015"

    @pytest.mark.asyncio
    async def test_short_duration_below_all_thresholds_returns_default(self):
        suggester = MockBillingCodeSuggester()
        code = await suggester.suggest("check-in", 5)
        assert code == "H0015"  # Default fallback


# ---------------------------------------------------------------------------
# MockResourceMatcher
# ---------------------------------------------------------------------------

class TestMockResourceMatcher:
    def _make_resources(self):
        return [
            {
                "name": "City Housing Authority",
                "resource_type": "housing",
                "location": "Downtown",
                "zipcode": "12345",
                "phone": "555-0100",
                "availability": "Mon-Fri 9am-5pm",
                "is_active": True,
            },
            {
                "name": "Community Food Bank",
                "resource_type": "food_bank",
                "location": "Eastside",
                "zipcode": "12346",
                "phone": "555-0101",
                "availability": "Daily",
                "is_active": True,
            },
            {
                "name": "Recovery Center",
                "resource_type": "substance_abuse treatment",
                "location": "Midtown",
                "zipcode": "12347",
                "phone": "555-0102",
                "availability": "24/7",
                "is_active": True,
            },
            {
                "name": "Inactive Shelter",
                "resource_type": "housing",
                "location": "Westside",
                "is_active": False,
            },
        ]

    @pytest.mark.asyncio
    async def test_housing_need_matches_housing_resource(self):
        matcher = MockResourceMatcher()
        resources = self._make_resources()
        matches = await matcher.match(["housing"], "Downtown", resources)
        names = [m.name for m in matches]
        assert "City Housing Authority" in names

    @pytest.mark.asyncio
    async def test_inactive_resource_excluded(self):
        matcher = MockResourceMatcher()
        resources = self._make_resources()
        matches = await matcher.match(["housing"], "Any", resources)
        names = [m.name for m in matches]
        assert "Inactive Shelter" not in names

    @pytest.mark.asyncio
    async def test_no_match_returns_empty(self):
        matcher = MockResourceMatcher()
        resources = self._make_resources()
        matches = await matcher.match(["legal"], "Downtown", resources)
        assert matches == []

    @pytest.mark.asyncio
    async def test_results_sorted_by_score_descending(self):
        matcher = MockResourceMatcher()
        resources = self._make_resources()
        matches = await matcher.match(["housing", "food"], "Any", resources)
        scores = [m.match_score for m in matches]
        assert scores == sorted(scores, reverse=True)

    @pytest.mark.asyncio
    async def test_match_score_between_0_and_1(self):
        matcher = MockResourceMatcher()
        resources = self._make_resources()
        matches = await matcher.match(["housing"], "Any", resources)
        for m in matches:
            assert 0.0 <= m.match_score <= 1.0

    @pytest.mark.asyncio
    async def test_empty_needs_returns_empty(self):
        matcher = MockResourceMatcher()
        resources = self._make_resources()
        matches = await matcher.match([], "Any", resources)
        assert matches == []

    @pytest.mark.asyncio
    async def test_returns_at_most_10_results(self):
        matcher = MockResourceMatcher()
        # Create 15 housing resources
        resources = [
            {"name": f"Housing {i}", "resource_type": "housing", "location": "X", "is_active": True}
            for i in range(15)
        ]
        matches = await matcher.match(["housing"], "Any", resources)
        assert len(matches) <= 10


# ---------------------------------------------------------------------------
# AIRegistry
# ---------------------------------------------------------------------------

class TestAIRegistry:
    def test_build_mock_registry_returns_registry(self):
        registry = AIRegistry.build_mock_registry()
        assert registry.sentiment_analyzer is not None
        assert registry.soap_generator is not None
        assert registry.billing_suggester is not None
        assert registry.resource_matcher is not None
        assert registry.roleplay_simulator is not None

    @pytest.mark.asyncio
    async def test_registry_sentiment_analyzer_works(self):
        registry = AIRegistry.build_mock_registry()
        result = await registry.sentiment_analyzer.analyze("I feel hopeful.")
        assert result.risk_score is not None
