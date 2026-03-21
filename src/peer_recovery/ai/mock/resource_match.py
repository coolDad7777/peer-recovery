"""Mock resource matcher using keyword matching."""
from peer_recovery.ai.interfaces import ResourceMatch


class MockResourceMatcher:
    """Keyword-based resource matching."""

    # Keyword -> resource type mapping
    NEED_TO_TYPE = {
        "housing": ["housing", "shelter"],
        "food": ["food_bank", "meal"],
        "medical": ["clinic", "hospital", "healthcare"],
        "mental_health": ["mental_health", "psychiatry", "counseling"],
        "substance_abuse": ["substance_abuse", "treatment", "recovery"],
        "employment": ["job_training", "employment"],
        "transportation": ["transportation", "bus"],
        "legal": ["legal_aid", "court"],
        "childcare": ["childcare", "daycare"],
        "education": ["education", "school", "gED"],
    }

    async def match(self, client_needs: list[str], location: str, resources: list[dict]) -> list[ResourceMatch]:
        """
        Match client needs to available resources.

        Args:
            client_needs: List of client needs
            location: Client location
            resources: List of available resources

        Returns:
            List of matched resources with scores
        """
        matches = []

        for resource in resources:
            if not resource.get("is_active"):
                continue

            # Calculate match score based on need keywords
            score = 0.0
            for need in client_needs:
                need_lower = need.lower()
                resource_lower = (
                    resource.get("name", "") + " " + resource.get("resource_type", "")
                ).lower()

                # Direct keyword match
                if need_lower in resource_lower:
                    score += 1.0
                # Partial match using type mapping
                else:
                    for keyword, types in self.NEED_TO_TYPE.items():
                        if keyword in need_lower:
                            for rtype in types:
                                if rtype in resource_lower:
                                    score += 0.5
                                    break

            # Normalize score by number of needs
            if client_needs:
                score = min(1.0, score / len(client_needs))
            else:
                score = 0.0

            # Create match if score > 0
            if score > 0:
                matches.append(
                    ResourceMatch(
                        name=resource.get("name", "Unknown"),
                        resource_type=resource.get("resource_type", "unknown"),
                        location=resource.get("location", location),
                        zipcode=resource.get("zipcode"),
                        phone=resource.get("phone"),
                        availability=resource.get("availability"),
                        match_score=score,
                    )
                )

        # Sort by score descending
        matches.sort(key=lambda x: x.match_score, reverse=True)
        return matches[:10]  # Return top 10
