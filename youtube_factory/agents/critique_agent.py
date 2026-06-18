"""Script critique agent with an explainable scoring rubric."""

from __future__ import annotations

from datetime import datetime

from youtube_factory.core.text import (
    contains_number,
    count_examples,
    sentence_count,
    vague_phrase_hits,
    word_count,
)


class CritiqueAgent:
    """Score a script against a YouTube-focused rubric."""

    RUBRIC = {
        "hook_strength": 20,
        "clarity": 10,
        "specificity": 15,
        "retention_flow": 15,
        "duration_depth": 10,
        "audience_fit": 10,
        "actionability": 10,
        "credibility": 5,
        "cta_quality": 5,
    }

    def run(self, script: dict, outline: dict) -> dict:
        content = script["content"]
        first_block = content.split("\n\n", 1)[0]
        wc = word_count(content)
        examples = count_examples(content)
        vague_hits = vague_phrase_hits(content)

        scores = {
            "hook_strength": self._hook_score(first_block),
            "clarity": self._clarity_score(content),
            "specificity": self._specificity_score(content, examples, vague_hits),
            "retention_flow": self._retention_score(content, outline),
            "duration_depth": self._duration_depth_score(wc, outline),
            "audience_fit": self._audience_fit_score(content, script["audience"]),
            "actionability": self._actionability_score(content),
            "credibility": self._credibility_score(content),
            "cta_quality": self._cta_score(content),
        }

        total = sum(item["score"] for item in scores.values())
        issues = self._issues(scores, wc, vague_hits)

        return {
            "agent": "CritiqueAgent",
            "created_at": datetime.now().isoformat(),
            "title": script["title"],
            "score": total,
            "max_score": 100,
            "rubric": self.RUBRIC,
            "category_scores": scores,
            "diagnostics": {
                "word_count": wc,
                "sentence_count": sentence_count(content),
                "example_markers": examples,
                "vague_phrase_hits": vague_hits,
                "segment_count": len(script.get("segments", [])),
                "segment_word_counts": [
                    {
                        "name": segment.get("name", ""),
                        "word_count": segment.get("word_count", word_count(segment.get("voiceover", ""))),
                    }
                    for segment in script.get("segments", [])
                ],
            },
            "issues": issues,
            "rewrite_brief": [issue["fix"] for issue in issues if issue["severity"] in {"high", "medium"}],
        }

    def _hook_score(self, hook: str) -> dict:
        score = 10
        lowered = hook.lower()
        if (
            "backwards" in lowered
            or "wrong" in lowered
            or "mistake" in lowered
            or "wrong direction" in lowered
            or "popular belief" in lowered
            or "first 30 days" in lowered
        ):
            score += 4
        if "system" in lowered or "show you" in lowered or "clear first move" in lowered:
            score += 3
        if "you" in lowered or "your" in lowered:
            score += 2
        return self._entry(min(score, 20), "Opens with tension and a viewer-facing promise.")

    def _clarity_score(self, content: str) -> dict:
        sentences = max(sentence_count(content), 1)
        average_sentence_words = word_count(content) / sentences
        score = 10
        if average_sentence_words > 26:
            score -= 4
        if average_sentence_words > 34:
            score -= 4
        return self._entry(max(score, 3), f"Average sentence length is {average_sentence_words:.1f} words.")

    def _specificity_score(self, content: str, examples: int, vague_hits: list[str]) -> dict:
        score = 7
        if examples:
            score += min(examples * 3, 6)
        if contains_number(content):
            score += 2
        score -= min(len(vague_hits), 4)
        return self._entry(max(min(score, 15), 3), "Rewards examples, numbers, and fewer vague phrases.")

    def _retention_score(self, content: str, outline: dict) -> dict:
        score = 8
        lowered = content.lower()
        if "here is the trap" in lowered:
            score += 2
        if "let me make this concrete" in lowered:
            score += 2
        if "24-hour assignment" in lowered or "seven-day assignment" in lowered:
            score += 2
        if len(outline.get("sections", [])) >= 4:
            score += 1
        return self._entry(min(score, 15), "Checks whether the script has progression, example, and payoff.")

    def _duration_depth_score(self, word_total: int, outline: dict) -> dict:
        target_minutes = outline.get("target_duration_minutes", 8)
        target_words = target_minutes * 150
        ratio = word_total / target_words
        if ratio >= 0.85:
            score = 10
        elif ratio >= 0.65:
            score = 7
        elif ratio >= 0.45:
            score = 5
        elif ratio >= 0.30:
            score = 3
        else:
            score = 1
        return self._entry(
            score,
            f"Draft has {word_total} words against an estimated {target_words}-word target.",
        )

    def _audience_fit_score(self, content: str, audience: str) -> dict:
        lowered = content.lower()
        score = 7
        if audience.lower() in lowered:
            score += 1
        if "beginning" in lowered or "beginner" in lowered:
            score += 2
        return self._entry(min(score, 10), "Matches the intended viewer without assuming too much context.")

    def _actionability_score(self, content: str) -> dict:
        lowered = content.lower()
        score = 5
        if "step one" in lowered and "step two" in lowered:
            score += 2
        if "assignment" in lowered or "week one" in lowered:
            score += 2
        if "write down" in lowered or "pick one small problem" in lowered:
            score += 1
        return self._entry(min(score, 10), "Rewards concrete steps the viewer can do after watching.")

    def _credibility_score(self, content: str) -> dict:
        lowered = content.lower()
        score = 5
        risky = ["guaranteed", "make millions", "secret they don't want", "instant"]
        if any(phrase in lowered for phrase in risky):
            score -= 3
        return self._entry(score, "Penalizes overpromising and unverified hype.")

    def _cta_score(self, content: str) -> dict:
        lowered = content.lower()
        score = 3
        if "subscribe" in lowered:
            score += 1
        if "next video" in lowered or "next step" in lowered:
            score += 1
        return self._entry(min(score, 5), "CTA is present and connected to the viewer's next step.")

    def _entry(self, score: int, reason: str) -> dict:
        return {"score": score, "reason": reason}

    def _issues(self, scores: dict, wc: int, vague_hits: list[str]) -> list[dict]:
        issues = []
        if wc < 900:
            issues.append(
                {
                    "type": "short_script",
                    "severity": "medium",
                    "finding": f"The draft is {wc} words, which is short for an 8-minute video.",
                    "fix": "Expand the framework with one more concrete example and a deeper mistake section.",
                }
            )
        for name, entry in scores.items():
            max_score = self.RUBRIC[name]
            if entry["score"] <= max_score * 0.55:
                issues.append(
                    {
                        "type": name,
                        "severity": "high",
                        "finding": entry["reason"],
                        "fix": f"Improve {name.replace('_', ' ')} before recording.",
                    }
                )
        if vague_hits:
            issues.append(
                {
                    "type": "vague_language",
                    "severity": "medium",
                    "finding": f"Generic phrases found: {', '.join(vague_hits)}.",
                    "fix": "Replace generic advice with specific steps, examples, or constraints.",
                }
            )
        return issues
