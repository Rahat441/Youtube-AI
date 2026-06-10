"""Script writing agent."""

from __future__ import annotations

from datetime import datetime

from youtube_factory.core.llm import LLMClient
from youtube_factory.core.text import word_count


class ScriptAgent:
    """Write a first draft from the outline."""

    def __init__(self, llm: LLMClient | None = None):
        self.llm = llm

    def run(self, outline: dict, tone: str = "clear, energetic, realistic") -> dict:
        topic = outline["topic"]
        natural_topic = self._natural_topic(topic)
        audience = outline["audience"]
        title = outline["title"]

        llm_result = self._draft_with_llm(outline=outline, tone=tone)
        if llm_result and llm_result.ok:
            content = llm_result.text
            draft_source = {
                "provider": llm_result.provider,
                "model": llm_result.model,
                "used_llm": True,
                "fallback_reason": None,
            }
        else:
            parts = [
                self._hook(natural_topic, audience),
                self._problem(natural_topic),
                self._framework(natural_topic),
                self._example(natural_topic),
                self._action_plan(natural_topic),
                self._cta(),
            ]
            content = "\n\n".join(parts)
            draft_source = {
                "provider": self.llm.provider if self.llm else "template",
                "model": self.llm.model if self.llm else None,
                "used_llm": False,
                "fallback_reason": self._fallback_reason(llm_result),
            }

        return {
            "agent": "ScriptAgent",
            "created_at": datetime.now().isoformat(),
            "title": title,
            "topic": topic,
            "natural_topic": natural_topic,
            "audience": audience,
            "tone": tone,
            "content": content,
            "word_count": word_count(content),
            "estimated_duration_seconds": int(word_count(content) / 150 * 60),
            "draft_source": draft_source,
            "production_notes": {
                "needs_fact_check": True,
                "voice_style": "direct, confident, not hypey",
                "editing_style": "fast educational pacing with checklist graphics",
            },
        }

    def _draft_with_llm(self, outline: dict, tone: str):
        if not self.llm or self.llm.is_template():
            return None

        section_summary = []
        for section in outline["sections"]:
            beats = "; ".join(section["beats"])
            section_summary.append(f"{section['name']}: {section['purpose']} Beats: {beats}")

        system = (
            "You are a YouTube scriptwriter for faceless educational videos. "
            "Write practical, specific scripts with strong openings, clear structure, "
            "and no exaggerated income claims. Do not include markdown headings unless "
            "they would be spoken naturally. Keep the script narration-ready."
        )
        user = (
            f"Title: {outline['title']}\n"
            f"Topic: {outline['topic']}\n"
            f"Audience: {outline['audience']}\n"
            f"Tone: {tone}\n"
            f"Target duration: {outline['target_duration_minutes']} minutes\n\n"
            "Retention strategy:\n"
            + "\n".join(f"- {item}" for item in outline["retention_strategy"])
            + "\n\nOutline sections:\n"
            + "\n".join(f"- {item}" for item in section_summary)
            + "\n\nWrite the full first draft script. Aim for 900-1200 words."
        )
        return self.llm.generate_text(system=system, user=user)

    def _fallback_reason(self, llm_result) -> str | None:
        if self.llm and self.llm.is_template():
            return None
        if llm_result:
            return llm_result.error
        return "No LLM client configured."

    def _hook(self, topic: str, audience: str) -> str:
        return (
            f"Most {audience} approach {topic} backwards. They start by asking, "
            "\"What should I post?\" when the better question is, \"What problem is my viewer "
            "already trying to solve?\"\n\n"
            "That one shift changes everything. In this video, I am going to show you a simple "
            "system you can use before you spend hours making content that nobody asked for."
        )

    def _problem(self, topic: str) -> str:
        return (
            f"Here is the trap: {topic} looks like a content problem, but in the beginning it is "
            "really a decision problem. You have too many possible niches, too many formats, and "
            "too much advice fighting for your attention.\n\n"
            "So you make one video about one thing, another video about something else, and then "
            "you wonder why nothing connects. The issue is not that you are lazy. The issue is "
            "that you do not have a filter for deciding what deserves your time."
        )

    def _framework(self, topic: str) -> str:
        return (
            "Use this four-step filter.\n\n"
            "Step one: choose one measurable viewer problem. Not a broad topic. A problem. "
            f"For example, instead of saying \"{topic},\" define the problem as, "
            "\"I do not know what video idea is worth making first.\"\n\n"
            "Step two: validate demand. Look for signs that people already ask this question: "
            "search suggestions, comments, forum posts, competitor titles, or repeated questions "
            "from your target audience.\n\n"
            "Step three: package the idea before you make it. Write the title, the first sentence, "
            "and the viewer payoff. If those three pieces are weak, the video will probably feel "
            "weak too.\n\n"
            "Step four: repeat the process and track evidence. Do not judge one video emotionally. "
            "Look at what people clicked, where they stopped watching, and what question they asked next."
        )

    def _example(self, topic: str) -> str:
        return (
            "Let me make this concrete.\n\n"
            f"A weak idea is: \"My tips for {topic}.\" That is vague. The viewer cannot tell what "
            "problem it solves.\n\n"
            f"A stronger idea is: \"The 30-minute test I would use before I start {topic}.\" "
            "Now there is a clear situation, a clear promise, and a reason to watch until the end."
        )

    def _action_plan(self, topic: str) -> str:
        return (
            "Here is your 24-hour assignment.\n\n"
            f"Write down five viewer problems related to {topic}. For each one, write a title, "
            "a first sentence, and the exact result the viewer should get by the end. Then pick "
            "the idea that feels the most specific, not the one that feels the biggest.\n\n"
            "Specific beats big in the beginning. Specific gives you a video people understand."
        )

    def _cta(self) -> str:
        return (
            "If you want the next step, save this and build your first five ideas using the same "
            "filter. And if you want more practical systems like this, subscribe so the next video "
            "can help you turn the idea into a full script."
        )

    def _natural_topic(self, topic: str) -> str:
        if topic.lower().startswith("make money"):
            return topic.replace("make money", "making money", 1)
        return topic
