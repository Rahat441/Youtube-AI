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
        angle = outline.get("angle", "simple operating system")
        blueprint = outline.get("script_blueprint", {})

        llm_result = self._draft_with_llm(outline=outline, tone=tone)
        if llm_result and llm_result.ok:
            content = llm_result.text
            segments = self._segments_from_llm(outline=outline, content=content)
            draft_source = {
                "provider": llm_result.provider,
                "model": llm_result.model,
                "used_llm": True,
                "fallback_reason": None,
            }
        else:
            segments = self._template_segments(outline, natural_topic, audience, angle)
            content = "\n\n".join(segment["voiceover"] for segment in segments)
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
            "segments": segments,
            "word_count": word_count(content),
            "estimated_duration_seconds": int(word_count(content) / 150 * 60),
            "target_word_count": blueprint.get("target_words", outline.get("target_duration_minutes", 8) * 150),
            "script_blueprint_summary": {
                "central_question": blueprint.get("central_question", ""),
                "thesis": blueprint.get("thesis", ""),
                "viewer_problem": blueprint.get("viewer_problem", ""),
                "viewer_payoff": blueprint.get("viewer_payoff", outline.get("viewer_payoff", "")),
            },
            "draft_source": draft_source,
            "production_notes": {
                "needs_fact_check": True,
                "voice_style": "direct, confident, not hypey",
                "editing_style": "background footage supports the narration; use text callouts for key decisions",
            },
        }

    def _template_segments(self, outline: dict, topic: str, audience: str, angle: str) -> list[dict]:
        blueprint = outline.get("script_blueprint", {})
        section_targets = {item["name"]: item for item in blueprint.get("segment_targets", [])}
        sections = outline.get("sections", [])
        voiceover_by_name = {
            "Hook": self._hook(topic, audience, angle, outline),
            "Problem": self._problem(topic, angle, blueprint),
            "Framework": self._framework(topic, angle, blueprint),
            "Example": self._example(topic, angle, blueprint),
            "Action Plan": self._action_plan(topic, angle, blueprint) + "\n\n" + self._cta(outline["title"]),
        }

        segments = []
        for section in sections:
            target = section_targets.get(section["name"], {})
            voiceover = voiceover_by_name.get(section["name"], "")
            segments.append(
                {
                    "name": section["name"],
                    "purpose": section["purpose"],
                    "duration_seconds": section["duration_seconds"],
                    "target_words": target.get("target_words", max(int(section["duration_seconds"] / 60 * 150), 60)),
                    "word_count": word_count(voiceover),
                    "voiceover": voiceover,
                    "beats": section.get("beats", []),
                    "on_screen_text": target.get("on_screen_text", section["name"]),
                    "visual_keywords": target.get("visual_keywords", section.get("b_roll", [])),
                    "b_roll": section.get("b_roll", []),
                }
            )
        return segments

    def _segments_from_llm(self, outline: dict, content: str) -> list[dict]:
        blueprint = outline.get("script_blueprint", {})
        visual_strategy = blueprint.get("visual_strategy", {})
        return [
            {
                "name": "Full Script",
                "purpose": "LLM-generated narration-ready draft.",
                "duration_seconds": int(word_count(content) / 150 * 60),
                "target_words": blueprint.get("target_words", outline.get("target_duration_minutes", 8) * 150),
                "word_count": word_count(content),
                "voiceover": content,
                "beats": [],
                "on_screen_text": outline.get("title", ""),
                "visual_keywords": [outline.get("topic", ""), visual_strategy.get("default_style", "")],
                "b_roll": [],
            }
        ]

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
            + "\n\nWrite the full first draft script. Aim for 900-1200 words. "
            "Make the narration understandable even if the viewer ignores the visuals."
        )
        return self.llm.generate_text(system=system, user=user)

    def _fallback_reason(self, llm_result) -> str | None:
        if self.llm and self.llm.is_template():
            return None
        if llm_result:
            return llm_result.error
        return "No LLM client configured."

    def _hook(self, topic: str, audience: str, angle: str, outline: dict) -> str:
        promise = outline.get("core_promise") or "give you a concrete next step"
        if angle == "beginner mistakes":
            return (
                f"The fastest way for {audience} to slow down {topic} is to copy the first tactic "
                "that sounds easy. It feels like action, but it usually creates the wrong kind of "
                "work.\n\n"
                f"In this video, I will show you the mistake to avoid first and how to {promise}."
            )
        if angle == "simple operating system":
            return (
                f"Most {audience} do not need more random tips about {topic}. They need an operating "
                "system, because random effort is almost impossible to repeat.\n\n"
                "So instead of giving you a pile of disconnected tactics, I am going to show you "
                "a simple system you can use before you waste time on the wrong move.\n\n"
                "And this matters because the first move sets the direction for everything after it. "
                "If that first move is vague, the rest of the work becomes harder to judge. If that "
                "first move is specific, every step after it gets cleaner."
            )
        if angle == "myths versus reality":
            return (
                f"There is a popular belief about {topic} that sounds helpful, but it points "
                f"{audience} in the wrong direction. The problem is not effort. The problem is "
                "choosing the wrong rule to follow.\n\n"
                "By the end, you will know what to ignore and what to do instead."
            )
        if angle in {"first 30 days", "time-boxed plan"}:
            return (
                f"The first 30 days of {topic} are where most {audience} make the work too big. "
                "They try to solve every problem at once, then lose momentum before anything can "
                "compound.\n\n"
                "In this video, I will give you a shorter plan with one clear first move."
            )
        if angle == "review comparison":
            return (
                f"Before you decide what to think about {topic}, you need a better filter than "
                "\"everyone says it is good\" or \"everyone says it is bad.\"\n\n"
                "A useful review does not just tell you whether something is popular. It tells you "
                "who it is actually for, who should skip it, and what tradeoff matters most."
            )
        if angle == "pov story":
            return (
                f"Imagine your life inside {topic}. Not as a definition, not as a list of facts, "
                "but as a situation you have to move through.\n\n"
                "The point of this POV is not just atmosphere. By the end, the story should reveal "
                "one useful lesson you can bring back to real life."
            )
        if angle == "curiosity gap":
            return (
                f"There is a version of {topic} that most videos explain too quickly. The simple "
                "answer sounds complete, but it leaves out the detail that makes the topic actually "
                "interesting.\n\n"
                "So in this video, we are going to slow down the obvious answer and look at what it misses."
            )
        return (
            f"Most {audience} approach {topic} backwards. They start with the obvious question, "
            "but skip the decision that would make the answer useful.\n\n"
            "That shift changes everything. In this video, I am going to show you a practical way "
            "to choose the next move with more confidence."
        )

    def _problem(self, topic: str, angle: str, blueprint: dict | None = None) -> str:
        blueprint = blueprint or {}
        viewer_problem = blueprint.get("viewer_problem", "")
        thesis = blueprint.get("thesis", "")
        if angle == "beginner mistakes":
            return (
                f"Here is the trap: with {topic}, the beginner mistake usually looks reasonable. "
                "You follow advice that is too broad, pick a target that is too vague, and then "
                "measure progress by how busy you feel.\n\n"
                "That is dangerous because busy work can hide a weak strategy. The fix is not to "
                "do more. The fix is to use a better filter before you commit your time.\n\n"
                f"The viewer problem is simple: {viewer_problem or 'people need a clearer first decision.'} "
                f"The thesis for this video is: {thesis or 'the first decision shapes every result after it.'}"
            )
        if angle == "simple operating system":
            return (
                f"Here is the trap: {topic} feels like an information problem, but in the beginning "
                "it is usually a process problem. You can collect advice forever and still not know "
                "what to do next.\n\n"
                "A system solves that. It gives you the same set of decisions to make each time, "
                "so you are not rebuilding your plan from scratch.\n\n"
                f"That matters because {self._pain_phrase(viewer_problem) or 'the viewer is tired of advice that does not become action.'}. "
                "When the process is unclear, every new tip looks equally important. That is how people "
                "end up with ten possible moves and no confidence in any of them.\n\n"
                "The better path is to make fewer decisions, but make them in the right order. First, "
                "you define the viewer problem. Then you check whether real people already care about "
                "that problem. Then you package one clear promise around it. That sequence is what turns "
                "a broad idea into something usable."
            )
        if angle == "myths versus reality":
            return (
                f"Here is the trap: myths about {topic} survive because they contain a little truth. "
                "That makes them easy to repeat and hard to question.\n\n"
                "But a half-true rule can still send you toward the wrong action. Before you copy "
                "the advice, you need to ask what problem it actually solves.\n\n"
                f"In this case, the viewer problem is: {viewer_problem or 'popular advice sounds useful but feels hard to apply.'} "
                "So the goal is not to collect more opinions. The goal is to separate the rule that "
                "sounds good from the rule that actually helps someone make a better first move."
            )
        if angle in {"first 30 days", "time-boxed plan"}:
            return (
                f"Here is the trap: the first month of {topic} should create evidence, not perfection. "
                "If you try to build the final version immediately, every decision feels heavier "
                "than it needs to be.\n\n"
                "The goal is to create a small test, learn from it, and use that evidence to choose "
                "the next move.\n\n"
                f"That directly solves the viewer problem: {viewer_problem or 'the viewer needs a plan they can actually start.'} "
                "A good first plan should remove decisions, not add them. It should tell you what to do, "
                "what to ignore, and what result counts as useful feedback."
            )
        if angle == "review comparison":
            return (
                f"Here is the trap: most reviews of {topic} focus on features before they define the "
                "viewer's situation. That makes the advice sound useful, but hard to apply.\n\n"
                "A better review starts with the decision. What problem is the viewer trying to solve? "
                "What would make this option a good fit? What would make it a waste of time?\n\n"
                f"The viewer problem is: {viewer_problem or 'people need a clearer decision filter.'}"
            )
        if angle == "pov story":
            return (
                f"Here is the trap: a POV video about {topic} can become empty if it only describes "
                "the scene. The viewer needs tension, decisions, and a takeaway.\n\n"
                "So the story has to do two jobs at once. It has to feel immersive, and it has to "
                "teach something true enough to matter after the scene ends.\n\n"
                f"The viewer problem is: {viewer_problem or 'the story needs a clear reason to exist.'}"
            )
        if angle == "curiosity gap":
            return (
                f"Here is the trap: curiosity about {topic} fades if the video only stacks random facts. "
                "The better move is to build one clear question and keep adding evidence around it.\n\n"
                "That way the viewer is not just hearing trivia. They are following a trail.\n\n"
                f"The viewer problem is: {viewer_problem or 'the surprising detail needs proof and context.'}"
            )
        return (
            f"Here is the trap: {topic} looks simple from the outside, but the first decisions "
            "carry most of the risk. If those decisions are vague, the work gets vague too.\n\n"
            "You need a filter that turns the topic into a specific problem and a specific next step.\n\n"
            f"The viewer problem is: {viewer_problem or 'the next step is not obvious yet.'}"
        )

    def _framework(self, topic: str, angle: str, blueprint: dict | None = None) -> str:
        blueprint = blueprint or {}
        proof_points = blueprint.get("proof_points", [])
        proof_line = f"\n\nWhy this works: {proof_points[0]}" if proof_points else ""
        if angle in {"first 30 days", "time-boxed plan"}:
            return (
                "Use this four-week starter plan.\n\n"
                f"Week one: choose one narrow problem inside {topic}. Do not choose the biggest "
                "version of the topic. Choose the version you can test quickly.\n\n"
                "The mistake here is trying to look advanced too early. A narrow problem gives you "
                "a real target. A broad topic gives you a research rabbit hole.\n\n"
                "Week two: validate demand. Look for repeated questions, search suggestions, comments, "
                "competitor titles, or any sign that people already care about this problem.\n\n"
                "You are not trying to prove the entire idea is perfect. You are trying to prove that "
                "real people already feel the pain strongly enough to search, click, comment, or ask.\n\n"
                "Week three: package the idea before you build it. Write the title, the opening line, "
                "and the viewer payoff. If those are unclear, the final result will feel unclear too.\n\n"
                "Week four: publish or run the test, then review the evidence. What did people click? "
                "Where did they lose interest? What question came up next?"
                f"{proof_line}"
            )
        if angle == "beginner mistakes":
            return (
                "Use this mistake filter.\n\n"
                "Step one: name the decision that creates the mistake. Is it the wrong audience, "
                "the wrong promise, the wrong example, or the wrong amount of complexity?\n\n"
                "Most people try to fix the visible symptom. They rewrite the title, change the tool, "
                "or copy a new tactic. But the real issue is usually one decision earlier.\n\n"
                f"Step two: shrink {topic} into one measurable viewer problem. Not a broad theme. "
                "A problem someone can recognize immediately.\n\n"
                "If the problem is measurable, you can tell whether the solution worked. If it is vague, "
                "you are left guessing.\n\n"
                "Step three: validate demand before you commit. Look for repeated questions, comments, "
                "search suggestions, or competitor titles that prove the problem is real.\n\n"
                "Step four: package the solution with a clear title, first sentence, and payoff. "
                "If those three pieces are strong, the rest of the work gets easier."
                f"{proof_line}"
            )
        if angle == "review comparison":
            return (
                "Use this review filter.\n\n"
                f"First, define the real use case for {topic}. A review without a use case is just "
                "an opinion floating in the air.\n\n"
                "Second, name the strongest reason someone would choose it. This gives the review "
                "fairness and keeps it from becoming lazy criticism.\n\n"
                "Third, name the hidden tradeoff. Every good decision has one. The viewer needs to "
                "know what they are giving up, not just what they are getting.\n\n"
                "Fourth, give the final fit. Who should consider it, who should skip it, and what "
                "should they check before deciding?"
                f"{proof_line}"
            )
        if angle == "pov story":
            return (
                "Use this POV structure.\n\n"
                f"Scene one: place the viewer inside {topic}. Give them a role, a setting, and a "
                "reason to care.\n\n"
                "Scene two: create a decision with consequences. The story needs pressure, otherwise "
                "it becomes decoration.\n\n"
                "Scene three: reveal the hidden rule. What does this world teach the viewer that a "
                "normal explanation would not?\n\n"
                "Scene four: bring the lesson back to real life. The ending should make the viewer "
                "feel like the POV changed how they understand the topic."
                f"{proof_line}"
            )
        if angle == "curiosity gap":
            return (
                "Use this curiosity structure.\n\n"
                f"First, state the obvious explanation for {topic}. Give the viewer the answer they "
                "probably expect.\n\n"
                "Second, introduce the detail that does not fit. This is the moment that makes the "
                "video worth continuing.\n\n"
                "Third, build the better explanation. Connect the detail to a larger pattern, not a "
                "pile of unrelated facts.\n\n"
                "Fourth, end with the changed takeaway. The viewer should leave with a cleaner way "
                "to understand the topic."
                f"{proof_line}"
            )
        return (
            "Use this four-step filter.\n\n"
            "Step one: choose one measurable viewer problem. Not a broad topic. A problem. "
            f"For example, instead of saying \"{topic},\" define the problem as, "
            "\"I do not know what first move is worth making.\"\n\n"
            "That single change makes the whole script sharper. A topic gives you information. "
            "A problem gives you tension, examples, and a reason for the viewer to stay.\n\n"
            "Step two: validate demand. Look for signs that people already ask this question: "
            "search suggestions, comments, forum posts, competitor titles, or repeated questions "
            "from your target audience.\n\n"
            "You do not need perfect data. You need enough evidence to know you are not inventing "
            "a problem nobody has.\n\n"
            "Step three: package the idea before you make it. Write the title, the first sentence, "
            "and the viewer payoff. If those three pieces are weak, the result will probably feel "
            "weak too.\n\n"
            "The title tells the viewer why this matters. The first sentence proves the video will not "
            "waste their time. The payoff tells them what they will be able to do by the end. Those are "
            "not tiny details. They are the spine of the entire script.\n\n"
            "Step four: repeat the process and track evidence. Do not judge one attempt emotionally. "
            "Look at what people clicked, where they stopped, and what question they asked next.\n\n"
            "That last part is important. You are not trying to guess your way into the perfect plan. "
            "You are building a feedback loop. Every attempt should leave you with a clearer view of "
            "what the audience understands, what they ignore, and what they still need explained.\n\n"
            "Before you move on, turn the system into a checklist. Problem, evidence, package, feedback. "
            "If one of those pieces is missing, do not treat the idea as ready. Fix the weak piece first. "
            "That is how you keep the work focused instead of drifting back into random advice."
            f"{proof_line}"
        )

    def _example(self, topic: str, angle: str, blueprint: dict | None = None) -> str:
        blueprint = blueprint or {}
        examples = blueprint.get("examples_to_use", [])
        if angle == "myths versus reality":
            return (
                "Let me make this concrete.\n\n"
                f"A myth-driven idea is: \"You just need to work harder at {topic}.\" That sounds "
                "motivating, but it does not tell the viewer what to change.\n\n"
                f"A stronger idea is: \"The one rule I would use before spending another week on "
                f"{topic}.\" Now there is tension, a clear decision, and a reason to keep watching.\n\n"
                f"In the edit, show this as a before-and-after: {self._example_line(examples, 0)} "
                f"Then replace it with: {self._example_line(examples, 1)}"
            )
        if angle in {"first 30 days", "time-boxed plan"}:
            return (
                "Let me make this concrete.\n\n"
                f"A weak first-month plan is: \"Learn everything about {topic}.\" That is too broad, "
                "so it turns into endless research.\n\n"
                f"A stronger first step is: \"Find one repeated problem, write one promise around it, "
                f"and test one simple version this week.\" That creates evidence instead of overwhelm.\n\n"
                "That is the difference between motion and feedback. Motion feels good for a day. "
                "Feedback tells you what to do next."
            )
        if angle == "review comparison":
            return (
                "Let me make this concrete.\n\n"
                f"A weak review says: \"{topic} is good\" or \"{topic} is bad.\" That gives the "
                "viewer a conclusion without a decision process.\n\n"
                "A stronger review says: \"Choose this if your main problem is one thing, skip it "
                "if your main problem is another thing.\" Now the viewer can apply the review to "
                "their own situation."
            )
        if angle == "pov story":
            return (
                "Let me make this concrete.\n\n"
                f"A weak POV about {topic} only describes what the viewer sees. A stronger POV gives "
                "the viewer a decision to make and a consequence to feel.\n\n"
                "That is what turns the format from background entertainment into a story with a point."
            )
        if angle == "curiosity gap":
            return (
                "Let me make this concrete.\n\n"
                f"A weak curiosity video about {topic} lists facts. A stronger one starts with one "
                "question, then uses every detail to make the answer more surprising and more clear.\n\n"
                "That structure keeps the video from feeling random."
            )
        return (
            "Let me make this concrete.\n\n"
            f"A weak idea is: \"My tips for {topic}.\" That is vague. The viewer cannot tell what "
            "problem it solves.\n\n"
            f"A stronger idea is: \"The 30-minute test I would use before I start {topic}.\" "
            "Now there is a clear situation, a clear promise, and a reason to watch until the end.\n\n"
            "The stronger version works because it gives the viewer a situation, a constraint, "
            "and a result. Those three pieces make the script easier to follow and easier to edit.\n\n"
            "It also gives the visuals something useful to do. The editor can show a timer, a simple "
            "checklist, a before-and-after title card, or a search page. But even if the visuals are "
            "just background footage, the viewer still understands the lesson because the narration "
            "is carrying the point."
        )

    def _action_plan(self, topic: str, angle: str, blueprint: dict | None = None) -> str:
        blueprint = blueprint or {}
        central_question = blueprint.get("central_question", "")
        if angle in {"first 30 days", "time-boxed plan"}:
            return (
                "Here is your seven-day assignment.\n\n"
                f"Pick one small problem related to {topic}. Spend one day collecting evidence, "
                "one day writing the promise, one day building the simplest version, and the rest "
                "of the week getting it in front of real people.\n\n"
                "Do not optimize everything yet. Your only job is to learn what deserves the next month.\n\n"
                f"If you get stuck, come back to this question: {central_question or 'What is the next useful test?'}"
            )
        if angle == "review comparison":
            return (
                "Here is your assignment.\n\n"
                f"Write three viewer situations for {topic}: someone who should say yes, someone who "
                "should say no, and someone who needs one more piece of evidence.\n\n"
                f"Use this question as the filter: {central_question or 'Who is this actually right for?'}"
            )
        if angle == "pov story":
            return (
                "Here is your assignment.\n\n"
                f"Write one POV scene for {topic}. Then write the lesson in one sentence. If the "
                "lesson is not clear, the scene needs a stronger decision.\n\n"
                f"Use this question as the filter: {central_question or 'What does this POV teach the viewer?'}"
            )
        if angle == "curiosity gap":
            return (
                "Here is your assignment.\n\n"
                f"Write the obvious answer about {topic}, then write the detail that complicates it. "
                "Build the script around the gap between those two things.\n\n"
                f"Use this question as the filter: {central_question or 'What does the obvious answer miss?'}"
            )
        return (
            "Here is your 24-hour assignment.\n\n"
            f"Write down five viewer problems related to {topic}. For each one, write a title, "
            "a first sentence, and the exact result the viewer should get by the end. Then pick "
            "the idea that feels the most specific, not the one that feels the biggest.\n\n"
            "Specific beats big in the beginning. Specific gives you something people understand.\n\n"
            f"Use this question as the filter: {central_question or 'What first decision would make the rest easier?'}\n\n"
            "If the answer is still fuzzy, make the problem smaller. A smaller problem is not weaker. "
            "It is easier to explain, easier to test, and easier for the viewer to act on immediately.\n\n"
            "That is the point of the whole system: make the next action obvious enough that the viewer "
            "can start before motivation fades."
        )

    def _cta(self, title: str) -> str:
        return (
            f"If you want the next step, save this and use the same filter to build your own version "
            f"of \"{title}.\" And if you want more practical systems like this, subscribe so the next "
            "video can help you turn the idea into a stronger draft."
        )

    def _natural_topic(self, topic: str) -> str:
        lowered = topic.lower()
        if lowered.startswith("myths about "):
            return topic[len("myths about "):].strip() or topic
        if lowered.startswith("30 day "):
            subject = topic[len("30 day "):].strip()
            if subject.lower().endswith(" plan"):
                subject = subject[:-len(" plan")].strip()
            return subject or topic
        if lowered.startswith("make money"):
            return topic.replace("make money", "making money", 1)
        return topic

    def _example_line(self, examples: list[str], index: int) -> str:
        if index < len(examples):
            return examples[index]
        return "a vague version next to a stronger version."

    def _pain_phrase(self, text: str) -> str:
        if not text:
            return ""
        phrase = text.strip().rstrip(".")
        if phrase.startswith("They "):
            phrase = "they " + phrase[len("They "):]
        return phrase
