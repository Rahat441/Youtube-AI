"""Small text analysis helpers used by deterministic agents."""

from __future__ import annotations

import re


VAGUE_PHRASES = [
    "work harder",
    "stay consistent",
    "just start",
    "take action",
    "be patient",
    "good niche",
    "provide value",
    "create content",
    "do your research",
]


def words(text: str) -> list[str]:
    """Return simple lowercase word tokens."""
    return re.findall(r"[a-zA-Z0-9']+", text.lower())


def word_count(text: str) -> int:
    """Count words."""
    return len(words(text))


def sentence_count(text: str) -> int:
    """Count sentence-like units."""
    return len([part for part in re.split(r"[.!?]+", text) if part.strip()])


def contains_number(text: str) -> bool:
    """Return whether text contains a digit."""
    return bool(re.search(r"\d", text))


def count_examples(text: str) -> int:
    """Estimate concrete examples by looking for example markers."""
    lowered = text.lower()
    markers = ["for example", "for instance", "imagine", "let's say", "such as", "example:"]
    return sum(lowered.count(marker) for marker in markers)


def vague_phrase_hits(text: str) -> list[str]:
    """Find vague phrases that often signal generic advice."""
    lowered = text.lower()
    return [phrase for phrase in VAGUE_PHRASES if phrase in lowered]

