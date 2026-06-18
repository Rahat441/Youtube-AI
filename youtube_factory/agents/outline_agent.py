"""Outline agent for retention-focused video structure."""

from __future__ import annotations

from datetime import datetime


class OutlineAgent:
    """Build a structured outline from a selected idea."""

    def run(self, research: dict, idea: dict, target_duration_minutes: int) -> dict:
        topic = research["topic"]
        audience = research["audience"]
        angle = idea.get("angle", "simple operating system")
        durations = self._durations(target_duration_minutes)

        sections = [
            {
                "name": "Hook",
                "duration_seconds": durations["Hook"],
                "purpose": "Create tension and promise a practical payoff.",
                "beats": self._hook_beats(topic, audience, idea),
                "b_roll": self._hook_b_roll(angle),
            },
            {
                "name": "Problem",
                "duration_seconds": durations["Problem"],
                "purpose": "Show why the viewer's current approach fails.",
                "beats": self._problem_beats(topic, angle),
                "b_roll": self._problem_b_roll(angle),
            },
            {
                "name": "Framework",
                "duration_seconds": durations["Framework"],
                "purpose": "Teach the core system.",
                "beats": self._framework_beats(topic, angle),
                "b_roll": ["whiteboard system", "search bar", "title draft", "analytics-style chart"],
            },
            {
                "name": "Example",
                "duration_seconds": durations["Example"],
                "purpose": "Make the framework concrete.",
                "beats": self._example_beats(topic, angle),
                "b_roll": ["before-after title cards", "example outline", "check marks"],
            },
            {
                "name": "Action Plan",
                "duration_seconds": durations["Action Plan"],
                "purpose": "Give the viewer a next step.",
                "beats": self._action_beats(topic, angle),
                "b_roll": ["timer", "notebook action list", "final checklist"],
            },
        ]

        return {
            "agent": "OutlineAgent",
            "created_at": datetime.now().isoformat(),
            "title": idea["title"],
            "topic": topic,
            "audience": audience,
            "angle": angle,
            "core_promise": idea.get("core_promise", ""),
            "viewer_payoff": idea.get("viewer_payoff", ""),
            "hook_concept": idea.get("hook_concept", ""),
            "target_duration_minutes": target_duration_minutes,
            "retention_strategy": self._retention_strategy(angle),
            "selected_idea": self._selected_idea_summary(idea),
            "script_blueprint": self._script_blueprint(
                research=research,
                idea=idea,
                sections=sections,
                target_duration_minutes=target_duration_minutes,
            ),
            "sections": sections,
        }

    def _durations(self, target_duration_minutes: int) -> dict[str, int]:
        base = {
            "Hook": 35,
            "Problem": 75,
            "Framework": 220,
            "Example": 90,
            "Action Plan": 70,
        }
        target_seconds = max(target_duration_minutes, 1) * 60
        scale = target_seconds / sum(base.values())
        return {name: max(int(seconds * scale), 20) for name, seconds in base.items()}

    def _hook_beats(self, topic: str, audience: str, idea: dict) -> list[str]:
        angle = idea.get("angle", "")
        if angle == "beginner mistakes":
            return [
                f"Name the mistake {audience} are most likely to make with {topic}.",
                "Show the cost of repeating that mistake.",
                f"Promise the safer first move: {idea.get('core_promise', 'a clearer next step')}.",
            ]
        if angle == "simple operating system":
            return [
                f"Contrast random effort with a simple operating system for {topic}.",
                "Show why scattered tips do not create repeatable progress.",
                f"Promise the system behind the title: {idea['title']}.",
            ]
        if angle == "myths versus reality":
            return [
                f"Challenge one popular belief about {topic}.",
                "Show why that belief creates the wrong first move.",
                "Open a loop about the replacement rule viewers should use instead.",
            ]
        if angle in {"first 30 days", "time-boxed plan"}:
            return [
                f"Frame the first 30 days of {topic} as the danger zone.",
                "Name what viewers should ignore at the beginning.",
                "Promise a short plan with a clear first action.",
            ]
        if angle == "review comparison":
            return [
                f"Name the decision viewers are trying to make about {topic}.",
                "Show what a bad comparison misses.",
                "Promise the criteria that actually matter.",
            ]
        if angle == "pov story":
            return [
                f"Drop the viewer into a specific POV scenario around {topic}.",
                "Show the tension inside that scenario.",
                "Promise the lesson hidden inside the story.",
            ]
        if angle == "curiosity gap":
            return [
                f"Open with a surprising claim or question about {topic}.",
                "Show why the obvious answer is incomplete.",
                "Promise the overlooked explanation.",
            ]
        return [
            idea.get("hook_concept") or f"Open with a specific viewer problem around {topic}.",
            "Show why the usual advice is incomplete.",
            "Promise a practical next step viewers can use today.",
        ]

    def _problem_beats(self, topic: str, angle: str) -> list[str]:
        if angle == "beginner mistakes":
            return [
                "Explain why the obvious first move creates wasted effort.",
                "Show the hidden cost of following generic advice.",
                "Transition from mistake-spotting into a better filter.",
            ]
        if angle == "simple operating system":
            return [
                "Explain why random tactics feel productive but do not compound.",
                "Show what breaks when there is no repeatable process.",
                "Transition into the operating system.",
            ]
        if angle == "myths versus reality":
            return [
                "Name the myth and why it sounds believable.",
                f"Show what actually matters when working on {topic}.",
                "Transition into the replacement rule.",
            ]
        if angle in {"first 30 days", "time-boxed plan"}:
            return [
                "Explain why the first month gets messy.",
                "Show which decisions should wait until later.",
                "Transition into the short action plan.",
            ]
        if angle == "review comparison":
            return [
                "Explain why surface-level reviews create the wrong decision.",
                "Show which criteria viewers usually ignore.",
                "Transition into a clearer comparison filter.",
            ]
        if angle == "pov story":
            return [
                "Explain the pressure inside the POV situation.",
                "Show the first wrong assumption the character/viewer makes.",
                "Transition into the lesson the story reveals.",
            ]
        if angle == "curiosity gap":
            return [
                "Explain why the popular explanation feels believable.",
                "Show the missing context most videos skip.",
                "Transition into the clearer answer.",
            ]
        return [
            "Explain the viewer's current blocker.",
            "Show the cost of solving the wrong problem.",
            "Transition into the framework.",
        ]

    def _framework_beats(self, topic: str, angle: str) -> list[str]:
        if angle == "beginner mistakes":
            return [
                "Step 1: identify the decision that causes the mistake.",
                "Step 2: replace it with one measurable viewer problem.",
                "Step 3: validate demand before committing time.",
                "Step 4: package the idea with a clear promise.",
            ]
        if angle in {"first 30 days", "time-boxed plan"}:
            return [
                "Week 1: choose one narrow viewer problem.",
                "Week 2: validate demand with visible evidence.",
                "Week 3: build one strong package before producing.",
                "Week 4: publish, review, and choose the next test.",
            ]
        if angle == "review comparison":
            return [
                "Criterion 1: what the viewer is actually trying to solve.",
                "Criterion 2: what the popular option does well.",
                "Criterion 3: where the popular option falls short.",
                "Criterion 4: who should choose it and who should skip it.",
            ]
        if angle == "pov story":
            return [
                "Scene 1: establish the world and the viewer's role.",
                "Scene 2: create a decision with consequences.",
                "Scene 3: reveal the hidden rule of the topic.",
                "Scene 4: bring the lesson back to the viewer's life.",
            ]
        if angle == "curiosity gap":
            return [
                "Clue 1: the obvious explanation.",
                "Clue 2: the detail that does not fit.",
                "Clue 3: the better explanation.",
                "Clue 4: what this changes for the viewer.",
            ]
        return [
            "Step 1: choose one measurable viewer problem.",
            "Step 2: validate demand before creating.",
            "Step 3: package the idea with title, hook, and payoff.",
            "Step 4: repeat and improve based on evidence.",
        ]

    def _example_beats(self, topic: str, angle: str) -> list[str]:
        if angle == "myths versus reality":
            return [
                f"Show a common myth-driven {topic} idea.",
                "Explain why that version attracts the wrong action.",
                "Rewrite it using the replacement rule.",
            ]
        if angle in {"first 30 days", "time-boxed plan"}:
            return [
                f"Walk through day one of a sample {topic} plan.",
                "Show what to skip in the first week.",
                "Show the stronger first action.",
            ]
        if angle == "review comparison":
            return [
                f"Compare a weak reason to choose {topic}.",
                "Apply the decision criteria.",
                "Show which viewer should say yes and which viewer should say no.",
            ]
        if angle == "pov story":
            return [
                f"Walk through a short POV moment around {topic}.",
                "Show the decision point.",
                "Connect the story back to the practical lesson.",
            ]
        if angle == "curiosity gap":
            return [
                f"Show the common surface explanation for {topic}.",
                "Reveal the overlooked detail.",
                "Rewrite the takeaway with the better explanation.",
            ]
        return [
            f"Walk through a sample {topic} idea.",
            "Show what a weak version looks like.",
            "Show the stronger packaged version.",
        ]

    def _action_beats(self, topic: str, angle: str) -> list[str]:
        if angle in {"first 30 days", "time-boxed plan"}:
            return [
                "Give a seven-day starter assignment.",
                "Tell viewers what to ignore until the assignment is done.",
                "Set up the final CTA naturally.",
            ]
        if angle == "review comparison":
            return [
                "Give a three-question decision checklist.",
                "Tell viewers which signal should change their choice.",
                "Set up the final CTA naturally.",
            ]
        if angle == "pov story":
            return [
                "Give viewers one reflection or scenario to test.",
                "Tell them what to notice in the story.",
                "Set up the final CTA naturally.",
            ]
        if angle == "curiosity gap":
            return [
                "Give viewers one claim to verify or one detail to notice.",
                "Tell them what to stop assuming.",
                "Set up the final CTA naturally.",
            ]
        return [
            "Give a 24-hour assignment.",
            "Tell them what to avoid.",
            "Set up the final CTA naturally.",
        ]

    def _retention_strategy(self, angle: str) -> list[str]:
        strategies = [
            "Start with a mistake or tension, not a bland welcome.",
            "Delay the full framework reveal until the problem is clear.",
            "Use an example before the final action plan.",
            "Keep the CTA after the core payoff.",
        ]
        if angle == "myths versus reality":
            strategies[0] = "Start by challenging a believable myth."
        if angle in {"first 30 days", "time-boxed plan"}:
            strategies[1] = "Use the time limit to create progression and urgency."
        if angle == "review comparison":
            strategies[0] = "Start with the decision viewers are already trying to make."
        if angle == "pov story":
            strategies[0] = "Start inside the POV scene before explaining the lesson."
        if angle == "curiosity gap":
            strategies[0] = "Start with a surprising detail, then delay the full explanation."
        return strategies

    def _selected_idea_summary(self, idea: dict) -> dict:
        return {
            "title": idea.get("title", ""),
            "score": idea.get("score"),
            "score_breakdown": idea.get("score_breakdown", {}),
            "matched_search_intent": idea.get("matched_search_intent", ""),
            "audience_pain": idea.get("audience_pain", ""),
            "source_inspiration": idea.get("source_inspiration", {}),
            "differentiation_note": idea.get("differentiation_note", ""),
            "evidence_strength": idea.get("evidence_strength", ""),
        }

    def _script_blueprint(
        self,
        research: dict,
        idea: dict,
        sections: list[dict],
        target_duration_minutes: int,
    ) -> dict:
        topic = research["topic"]
        topic_profile = research.get("topic_profile", {})
        display_topic = topic_profile.get("display_topic") or topic
        audience = research["audience"]
        audience_pain = idea.get("audience_pain") or self._first(research.get("audience_pains", []))
        matched_intent = idea.get("matched_search_intent") or self._first(research.get("search_intents", []))
        source = idea.get("source_inspiration", {})
        claims_to_verify = research.get("claims_to_verify", [])

        return {
            "format": "faceless_voiceover_script",
            "title": idea.get("title", ""),
            "target_words": max(target_duration_minutes, 1) * 150,
            "target_duration_seconds": max(target_duration_minutes, 1) * 60,
            "topic_subject": display_topic,
            "audience": audience,
            "viewer_problem": audience_pain,
            "matched_search_intent": matched_intent,
            "central_question": self._central_question(display_topic, audience, idea),
            "thesis": self._thesis(display_topic, idea),
            "hook_angle": idea.get("hook_concept") or self._first(sections[0].get("beats", [])),
            "emotional_tension": self._emotional_tension(idea.get("angle", ""), display_topic),
            "core_promise": idea.get("core_promise", ""),
            "viewer_payoff": idea.get("viewer_payoff", ""),
            "proof_points": self._proof_points(research, source),
            "examples_to_use": self._examples_to_use(display_topic, idea.get("angle", "")),
            "claims_to_verify": claims_to_verify,
            "visual_strategy": {
                "role": "Background visuals support pacing; the narration must still make sense without visuals.",
                "default_style": "random but relevant b-roll, simple text callouts, checklist graphics",
                "avoid": [
                    "visuals that introduce new claims not spoken in the script",
                    "overly literal stock clips that distract from the narration",
                ],
            },
            "segment_targets": [
                {
                    "name": section["name"],
                    "purpose": section["purpose"],
                    "duration_seconds": section["duration_seconds"],
                    "target_words": max(int(section["duration_seconds"] / 60 * 150), 60),
                    "beats": section["beats"],
                    "b_roll": section["b_roll"],
                    "on_screen_text": self._on_screen_text(section["name"], display_topic),
                    "visual_keywords": self._visual_keywords(section, display_topic),
                }
                for section in sections
            ],
        }

    def _central_question(self, display_topic: str, audience: str, idea: dict) -> str:
        angle = idea.get("angle", "")
        if angle == "beginner mistakes":
            return f"What mistake should {audience} avoid first with {display_topic}?"
        if angle in {"first 30 days", "time-boxed plan"}:
            return f"What should {audience} do first with {display_topic}?"
        if angle in {"myths versus reality", "contrarian correction"}:
            return f"What popular {display_topic} advice should {audience} stop trusting?"
        if angle == "review comparison":
            return f"Is {display_topic} actually the right choice for {audience}?"
        if angle == "pov story":
            return f"What would {audience} learn by experiencing {display_topic} as a POV story?"
        if angle == "curiosity gap":
            return f"What surprising part of {display_topic} are most videos missing?"
        return f"What repeatable system helps {audience} make progress with {display_topic}?"

    def _thesis(self, display_topic: str, idea: dict) -> str:
        angle = idea.get("angle", "")
        if angle == "beginner mistakes":
            return f"The fastest progress with {display_topic} comes from avoiding the obvious-but-wrong first move."
        if angle in {"first 30 days", "time-boxed plan"}:
            return f"The first phase of {display_topic} should create evidence, not perfection."
        if angle in {"myths versus reality", "contrarian correction"}:
            return f"Most advice about {display_topic} fails because it skips the decision that actually changes behavior."
        if angle == "review comparison":
            return f"The right decision about {display_topic} depends on the viewer's actual use case, not surface-level hype."
        if angle == "pov story":
            return f"A POV story about {display_topic} works when every scene reveals a useful lesson, not just atmosphere."
        if angle == "curiosity gap":
            return f"The most interesting part of {display_topic} is the missing context behind the obvious explanation."
        return f"{display_topic} gets easier when viewers use a repeatable decision system instead of random tips."

    def _emotional_tension(self, angle: str, display_topic: str) -> str:
        if angle == "beginner mistakes":
            return f"The viewer wants progress with {display_topic}, but the first tactic they copy may waste time."
        if angle in {"first 30 days", "time-boxed plan"}:
            return f"The viewer wants momentum with {display_topic}, but too many early decisions create overwhelm."
        if angle in {"myths versus reality", "contrarian correction"}:
            return f"The viewer wants clear advice about {display_topic}, but popular rules may point them the wrong way."
        if angle == "review comparison":
            return f"The viewer wants a confident decision about {display_topic}, but most reviews do not match their situation."
        if angle == "pov story":
            return f"The viewer wants to feel {display_topic}, but the story still needs a useful takeaway."
        if angle == "curiosity gap":
            return f"The viewer wants a surprising answer about {display_topic}, but curiosity fades without proof."
        return f"The viewer wants a clear next step for {display_topic}, but scattered advice makes every option feel equal."

    def _proof_points(self, research: dict, source: dict) -> list[str]:
        points = []
        if source:
            source_type = source.get("type", "research")
            if source_type == "breakout_video":
                points.append(
                    f"Use the breakout example '{source.get('title', '')}' as inspiration without copying it."
                )
            elif source_type == "title_pattern":
                points.append(
                    f"Use the YouTube title pattern '{source.get('pattern', '')}' as demand evidence."
                )
            elif source.get("note"):
                points.append(source["note"])

        for gap in research.get("opportunity_gaps", [])[:2]:
            points.append(gap)
        if not points:
            points.append("Use the audience pain and search intent as the main evidence for the script angle.")
        return points

    def _examples_to_use(self, display_topic: str, angle: str) -> list[str]:
        if angle == "beginner mistakes":
            return [
                f"A weak first move with {display_topic}.",
                "A stronger replacement decision the viewer can copy.",
            ]
        if angle in {"first 30 days", "time-boxed plan"}:
            return [
                f"A bloated first-month plan for {display_topic}.",
                "A simpler seven-day evidence-building plan.",
            ]
        if angle in {"myths versus reality", "contrarian correction"}:
            return [
                f"A believable myth about {display_topic}.",
                "The replacement rule that leads to a better first action.",
            ]
        if angle == "review comparison":
            return [
                f"A surface-level reason to choose {display_topic}.",
                "A better decision filter based on the viewer's actual use case.",
            ]
        if angle == "pov story":
            return [
                f"A short POV scene involving {display_topic}.",
                "The lesson the viewer should take from that scene.",
            ]
        if angle == "curiosity gap":
            return [
                f"A common explanation for {display_topic}.",
                "The overlooked detail that makes the story more interesting.",
            ]
        return [
            f"A vague approach to {display_topic}.",
            "A specific problem, promise, and first action.",
        ]

    def _on_screen_text(self, section_name: str, display_topic: str) -> str:
        labels = {
            "Hook": f"{display_topic}: the first decision matters",
            "Problem": "Why the usual approach fails",
            "Framework": "The repeatable system",
            "Example": "Weak idea -> stronger idea",
            "Action Plan": "Your next step",
        }
        return labels.get(section_name, display_topic)

    def _visual_keywords(self, section: dict, display_topic: str) -> list[str]:
        keywords = [display_topic.lower()]
        keywords.extend(section.get("b_roll", []))
        return keywords[:6]

    def _first(self, items: list[str]) -> str:
        return items[0] if items else ""

    def _hook_b_roll(self, angle: str) -> list[str]:
        if angle == "myths versus reality":
            return ["myth crossed out", "confusing advice montage", "simple replacement rule"]
        if angle in {"first 30 days", "time-boxed plan"}:
            return ["calendar close-up", "day-one checklist", "progress timeline"]
        if angle == "review comparison":
            return ["comparison table", "pros and cons cards", "decision checklist"]
        if angle == "pov story":
            return ["first-person scene", "environment details", "POV title card"]
        if angle == "curiosity gap":
            return ["question mark title card", "surprising detail close-up", "mystery timeline"]
        return ["confused dashboard", "messy notes", "simple checklist reveal"]

    def _problem_b_roll(self, angle: str) -> list[str]:
        if angle == "simple operating system":
            return ["scattered sticky notes", "repeating workflow diagram", "clean process map"]
        if angle == "beginner mistakes":
            return ["warning labels", "wrong-way arrows", "highlighted mistake list"]
        if angle == "review comparison":
            return ["misleading review snippets", "wrong purchase decision", "criteria checklist"]
        if angle == "pov story":
            return ["tense POV moment", "decision fork", "scene detail highlight"]
        if angle == "curiosity gap":
            return ["common answer crossed out", "missing clue", "highlighted evidence"]
        return ["dead-end arrows", "low-result dashboard", "highlighted decision point"]
