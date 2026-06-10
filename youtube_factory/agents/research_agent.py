"""Research agent for turning a topic into a useful creative brief."""

from __future__ import annotations

from datetime import datetime


class ResearchAgent:
    """Build an offline research brief from topic, audience, and style."""

    def run(self, topic: str, audience: str, style: str) -> dict:
        topic_clean = topic.strip()
        audience_clean = audience.strip() or "beginners"

        audience_pains = [
            f"They want {topic_clean} to feel achievable instead of overwhelming.",
            "They are tired of generic advice that does not tell them what to do next.",
            "They worry they will waste time on the wrong strategy.",
            "They need examples they can copy, test, and adapt.",
        ]

        search_intents = [
            f"how to start with {topic_clean}",
            f"{topic_clean} for {audience_clean}",
            f"mistakes to avoid with {topic_clean}",
            f"step by step {topic_clean} guide",
            f"best strategy for {topic_clean}",
        ]

        content_angles = [
            {
                "angle": "beginner mistakes",
                "promise": "help viewers avoid the most expensive early errors",
                "why_it_works": "mistake-led videos create tension quickly",
            },
            {
                "angle": "simple operating system",
                "promise": "give viewers a repeatable process instead of scattered tips",
                "why_it_works": "systems feel practical and rewatchable",
            },
            {
                "angle": "myths versus reality",
                "promise": "replace popular assumptions with a clearer path",
                "why_it_works": "contrarian framing makes the opening stronger",
            },
            {
                "angle": "first 30 days",
                "promise": "show exactly what to do in the first month",
                "why_it_works": "time-boxed plans reduce decision fatigue",
            },
        ]

        claims_to_verify = [
            f"Any current platform rules, monetization requirements, or policy details related to {topic_clean}.",
            "Specific income claims, growth claims, tool pricing, or performance numbers.",
            "Copyright, licensing, and reuse rules for any recommended media workflow.",
        ]

        return {
            "agent": "ResearchAgent",
            "created_at": datetime.now().isoformat(),
            "topic": topic_clean,
            "audience": audience_clean,
            "style": style,
            "audience_pains": audience_pains,
            "search_intents": search_intents,
            "content_angles": content_angles,
            "claims_to_verify": claims_to_verify,
            "notes": [
                "This is an offline brief. Add web/API research later for live trend and competitor data.",
                "Use claims_to_verify before publishing anything with current rules or financial claims.",
            ],
        }

