"""Idea generation and ranking."""

from __future__ import annotations

from datetime import datetime


class IdeaAgent:
    """Create scored video ideas from a research brief."""

    def run(self, research: dict, count: int = 5) -> dict:
        topic = research["topic"]
        display_topic = self._display_topic(topic)
        audience = research["audience"]
        angles = research["content_angles"]

        ideas = []
        title_patterns = [
            "The Beginner System for {topic}",
            "{topic}: 7 Mistakes Beginners Make",
            "I Would Start {topic} This Way in 2026",
            "The Simple 30-Day Plan for {topic}",
            "Stop Doing {topic} the Hard Way",
        ]

        for index, pattern in enumerate(title_patterns[:count]):
            angle = angles[index % len(angles)]
            score = self._score_idea(index=index, angle=angle)
            ideas.append(
                {
                    "rank": index + 1,
                    "title": pattern.format(topic=display_topic),
                    "core_promise": angle["promise"],
                    "angle": angle["angle"],
                    "target_audience": audience,
                    "why_it_might_work": angle["why_it_works"],
                    "viewer_payoff": f"By the end, viewers know a concrete next step for {topic}.",
                    "thumbnail_concept": self._thumbnail_for(angle["angle"], topic),
                    "difficulty": ["easy", "medium", "medium", "easy", "hard"][index],
                    "score": score,
                }
            )

        ideas.sort(key=lambda idea: idea["score"], reverse=True)
        for rank, idea in enumerate(ideas, 1):
            idea["rank"] = rank

        return {
            "agent": "IdeaAgent",
            "created_at": datetime.now().isoformat(),
            "topic": topic,
            "ideas": ideas,
            "selected_idea": ideas[0],
        }

    def _score_idea(self, index: int, angle: dict) -> int:
        base = 70
        if angle["angle"] in {"beginner mistakes", "simple operating system"}:
            base += 12
        if index in {0, 1, 3}:
            base += 6
        return min(base, 95)

    def _thumbnail_for(self, angle: str, topic: str) -> str:
        if angle == "beginner mistakes":
            return f"Split screen: 'Wrong Way' versus 'Smart Way' for {topic}."
        if angle == "simple operating system":
            return f"Clean checklist visual labeled '{topic.title()} System'."
        if angle == "myths versus reality":
            return "Big crossed-out myth with a simple replacement rule."
        return "Calendar-style 30-day plan with one highlighted first step."

    def _display_topic(self, topic: str) -> str:
        if topic.lower().startswith("make money"):
            return topic.replace("make money", "Making Money", 1)
        return topic[:1].upper() + topic[1:]
