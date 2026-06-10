"""Outline agent for retention-focused video structure."""

from __future__ import annotations

from datetime import datetime


class OutlineAgent:
    """Build a structured outline from a selected idea."""

    def run(self, research: dict, idea: dict, target_duration_minutes: int) -> dict:
        topic = research["topic"]
        audience = research["audience"]

        sections = [
            {
                "name": "Hook",
                "duration_seconds": 35,
                "purpose": "Create tension and promise a practical payoff.",
                "beats": [
                    f"Name the common wrong approach to {topic}.",
                    "Promise a simpler system viewers can use today.",
                    "Open a loop about the one step most beginners skip.",
                ],
                "b_roll": ["confused creator dashboard", "messy notes", "simple checklist reveal"],
            },
            {
                "name": "Problem",
                "duration_seconds": 75,
                "purpose": "Show why the viewer's current approach fails.",
                "beats": [
                    "Explain the beginner trap.",
                    "Show the cost of chasing random tips.",
                    "Transition into the framework.",
                ],
                "b_roll": ["dead-end arrows", "low-view video grid", "highlighted mistake list"],
            },
            {
                "name": "Framework",
                "duration_seconds": 220,
                "purpose": "Teach the core system.",
                "beats": [
                    "Step 1: choose one measurable viewer problem.",
                    "Step 2: validate demand before creating.",
                    "Step 3: package the idea with title, hook, and payoff.",
                    "Step 4: repeat and improve based on evidence.",
                ],
                "b_roll": ["whiteboard system", "search bar", "title draft", "analytics-style chart"],
            },
            {
                "name": "Example",
                "duration_seconds": 90,
                "purpose": "Make the framework concrete.",
                "beats": [
                    f"Walk through a sample {topic} idea.",
                    "Show what a weak version looks like.",
                    "Show the stronger packaged version.",
                ],
                "b_roll": ["before-after title cards", "example outline", "check marks"],
            },
            {
                "name": "Action Plan",
                "duration_seconds": 70,
                "purpose": "Give the viewer a next step.",
                "beats": [
                    "Give a 24-hour assignment.",
                    "Tell them what to avoid.",
                    "Set up the final CTA naturally.",
                ],
                "b_roll": ["timer", "notebook action list", "final checklist"],
            },
        ]

        return {
            "agent": "OutlineAgent",
            "created_at": datetime.now().isoformat(),
            "title": idea["title"],
            "topic": topic,
            "audience": audience,
            "target_duration_minutes": target_duration_minutes,
            "retention_strategy": [
                "Start with a mistake or tension, not a bland welcome.",
                "Delay the full framework reveal until the problem is clear.",
                "Use an example before the final action plan.",
                "Keep the CTA after the core payoff.",
            ],
            "sections": sections,
        }

