"""Idea generation and ranking."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any


class IdeaAgent:
    """Create scored video ideas from a research brief."""

    SCORE_WEIGHTS = {
        "youtube_demand": 35,
        "audience_fit": 20,
        "differentiation_gap": 15,
        "packaging_strength": 15,
        "feasibility": 10,
        "freshness_evidence": 5,
    }

    FALLBACK_ANGLES = {
        "beginner mistakes": {
            "angle": "beginner mistakes",
            "promise": "help viewers avoid the most expensive early errors",
            "why_it_works": "mistake-led videos create tension quickly",
        },
        "simple operating system": {
            "angle": "simple operating system",
            "promise": "give viewers a repeatable process instead of scattered tips",
            "why_it_works": "systems feel practical and rewatchable",
        },
        "myths versus reality": {
            "angle": "myths versus reality",
            "promise": "replace popular assumptions with a clearer path",
            "why_it_works": "contrarian framing makes the opening stronger",
        },
        "first 30 days": {
            "angle": "first 30 days",
            "promise": "show exactly what to do in the first month",
            "why_it_works": "time-boxed plans reduce decision fatigue",
        },
        "step-by-step search intent": {
            "angle": "step-by-step search intent",
            "promise": "answer the exact how-to demand visible in current YouTube results",
            "why_it_works": "how-to titles signal active beginner search demand",
        },
        "contrarian correction": {
            "angle": "contrarian correction",
            "promise": "show what the current advice gets wrong and replace it with a better rule",
            "why_it_works": "contrarian titles create curiosity when backed by practical examples",
        },
        "time-boxed plan": {
            "angle": "time-boxed plan",
            "promise": "give viewers a clear plan they can follow in a specific window",
            "why_it_works": "time constraints make the promise feel concrete",
        },
        "review comparison": {
            "angle": "review comparison",
            "promise": "help viewers compare options and avoid the wrong choice",
            "why_it_works": "review and comparison videos catch high-intent viewers",
        },
        "pov story": {
            "angle": "pov story",
            "promise": "make the topic feel immersive through a specific point of view",
            "why_it_works": "POV packaging creates narrative curiosity",
        },
        "curiosity gap": {
            "angle": "curiosity gap",
            "promise": "reveal a surprising detail or overlooked story",
            "why_it_works": "curiosity-led videos work when the topic has broad interest",
        },
    }

    def run(self, research: dict, count: int = 5) -> dict:
        """Generate a larger candidate pool, score it, and return the top ideas."""
        profile = self._topic_profile(research)
        topic = research["topic"]
        display_topic = profile["display_topic"]
        audience = research["audience"]
        angles = research["content_angles"]
        candidate_count = max(count, 5)

        candidates = self._candidate_pool(research, profile)
        ideas = []
        for index, candidate in enumerate(candidates, 1):
            angle = self._angle_for(candidate["angle"], angles)
            score_breakdown = self._score_breakdown(candidate, research, profile)
            quality_penalty, quality_notes = self._quality_penalty(candidate, research, profile)
            score = max(sum(score_breakdown.values()) - quality_penalty, 0)
            ideas.append(
                {
                    "rank": index,
                    "title": candidate["title"],
                    "core_promise": angle["promise"],
                    "angle": angle["angle"],
                    "target_audience": audience,
                    "why_it_might_work": angle["why_it_works"],
                    "viewer_payoff": self._viewer_payoff(angle["angle"], topic, display_topic),
                    "hook_concept": self._hook_concept(angle["angle"], topic, audience, display_topic),
                    "thumbnail_concept": self._thumbnail_for(angle["angle"], display_topic),
                    "difficulty": candidate["difficulty"],
                    "score": min(score, 100),
                    "score_breakdown": score_breakdown,
                    "quality_penalty": quality_penalty,
                    "quality_notes": quality_notes,
                    "matched_search_intent": candidate["matched_search_intent"],
                    "audience_pain": candidate["audience_pain"],
                    "audience_pain_category": candidate["audience_pain_category"],
                    "audience_pain_topic": candidate["audience_pain_topic"],
                    "audience_pain_signal_score": candidate["audience_pain_signal_score"],
                    "pain_match_reason": candidate["pain_match_reason"],
                    "source_inspiration": candidate["source_inspiration"],
                    "source_diversity_key": self._source_diversity_key(candidate["source_inspiration"]),
                    "differentiation_note": candidate["differentiation_note"],
                    "evidence_strength": candidate["evidence_strength"],
                    "alternate_titles": self._alternate_titles(candidate, research, profile),
                    "evidence": self._evidence(research),
                }
            )

        ideas.sort(
            key=lambda idea: (
                idea["score"],
                idea["score_breakdown"]["youtube_demand"],
                idea["score_breakdown"]["audience_fit"],
            ),
            reverse=True,
        )
        ideas = self._diversify_ideas(ideas, candidate_count)
        for rank, idea in enumerate(ideas, 1):
            idea["rank"] = rank
            idea["why_this_ranked"] = self._why_ranked(idea, research)
            if rank == 1:
                idea["why_this_won"] = idea["why_this_ranked"]

        return {
            "agent": "IdeaAgent",
            "created_at": datetime.now().isoformat(),
            "topic": topic,
            "scoring_model": {
                "priority": "youtube_demand_plus_audience_fit",
                "weights": self.SCORE_WEIGHTS,
            },
            "candidate_count": len(candidates),
            "ideas": ideas[:count],
            "selected_idea": ideas[0],
            "why_selected_idea": ideas[0]["why_this_won"],
        }

    def _candidate_pool(self, research: dict, profile: dict) -> list[dict]:
        """Build 8-12 candidate ideas from research signals."""
        display_topic = profile["display_topic"]
        audience = research["audience"]
        search_intents = research.get("search_intents", [])
        audience_pains = research.get("audience_pains", [])
        opportunity_gaps = research.get("opportunity_gaps", [])
        youtube_insights = research.get("youtube_insights", {})
        title_patterns = research.get("title_patterns", [])
        breakout_videos = research.get("breakout_videos", [])
        recommended_lanes = research.get("recommended_niche_lanes", [])
        content_gaps = research.get("content_gaps", [])
        channel_outperformers = research.get("channel_outperformers", [])
        best_opportunity = research.get("best_research_opportunity", {})

        candidates = []

        # Niche-lane candidates are the most direct use of the redesigned
        # research agent. They let YouTube stats decide whether the topic should
        # become POV, education, instruction, review, or random curiosity.
        for lane in recommended_lanes[:5]:
            candidates.append(self._candidate_from_niche_lane(lane, research, profile))

        if best_opportunity:
            candidates.append(self._candidate_from_best_opportunity(best_opportunity, research, profile))

        for gap in content_gaps[:4]:
            candidates.append(self._candidate_from_content_gap(gap, research, profile))

        for pattern in title_patterns:
            candidate = self._candidate_from_pattern(pattern, research, profile)
            if candidate:
                candidates.append(candidate)

        for video in breakout_videos[:4]:
            candidates.append(self._candidate_from_breakout(video, research, profile))

        for video in channel_outperformers[:3]:
            candidates.append(self._candidate_from_channel_outperformer(video, research, profile))

        candidates.extend(
            [
                self._candidate(
                    title=self._how_to_title(display_topic, research, profile),
                    angle="step-by-step search intent",
                    research=research,
                    matched_search_intent=self._find_intent(search_intents, "how to"),
                    audience_pain=self._pick_pain(audience_pains, 0),
                    source_inspiration=self._source("offline_template", "Search-intent starter idea."),
                    differentiation_note=self._pick_gap(opportunity_gaps, "Use a practical first-step framing."),
                    evidence_strength=self._evidence_strength(youtube_insights, "offline"),
                    difficulty="easy",
                    candidate_tags=["how_to", "beginner"],
                ),
                self._candidate(
                    title=f"{display_topic} for {self._audience_label(audience)}: The First Clear Step",
                    angle="simple operating system",
                    research=research,
                    matched_search_intent=self._find_intent(search_intents, audience),
                    audience_pain=self._pick_pain(audience_pains, 1),
                    source_inspiration=self._source("audience_fit", "Built around the target viewer."),
                    differentiation_note="Makes the viewer segment obvious in the title.",
                    evidence_strength=self._evidence_strength(youtube_insights, "offline"),
                    difficulty="easy",
                    candidate_tags=["beginner", "audience", "how_to"],
                ),
                self._candidate(
                    title=self._mistake_title(display_topic),
                    angle="beginner mistakes",
                    research=research,
                    matched_search_intent=self._find_intent(search_intents, "mistakes"),
                    audience_pain=self._pick_pain(audience_pains, 2),
                    source_inspiration=self._source("offline_template", "Mistake-led packaging."),
                    differentiation_note="Uses tension around avoidable errors.",
                    evidence_strength=self._evidence_strength(youtube_insights, "offline"),
                    difficulty="medium",
                    candidate_tags=["mistake", "mistakes", "numbered_list"],
                ),
                self._candidate(
                    title=self._truth_title(display_topic, research),
                    angle="myths versus reality",
                    research=research,
                    matched_search_intent=self._find_intent(search_intents, "best strategy"),
                    audience_pain=self._pick_pain(audience_pains, 1),
                    source_inspiration=self._source("offline_template", "Contrarian correction idea."),
                    differentiation_note="Challenges common assumptions instead of adding more tips.",
                    evidence_strength=self._evidence_strength(youtube_insights, "offline"),
                    difficulty="medium",
                    candidate_tags=["myth", "contrarian"],
                ),
                self._candidate(
                    title=(
                        f"The First 30 Days of {display_topic}: A Simple Plan"
                        if self._supports_plan_title(research, profile)
                        else self._every_day_title(display_topic, research)
                    ),
                    angle=(
                        "time-boxed plan"
                        if self._supports_plan_title(research, profile)
                        else "curiosity gap"
                    ),
                    research=research,
                    matched_search_intent=self._find_intent(search_intents, "step by step"),
                    audience_pain=self._pick_pain(audience_pains, 3),
                    source_inspiration=self._source("offline_template", "Time-boxed action plan."),
                    differentiation_note="Adds a concrete timeframe to reduce decision fatigue.",
                    evidence_strength=self._evidence_strength(youtube_insights, "offline"),
                    difficulty="easy" if self._supports_plan_title(research, profile) else "medium",
                    candidate_tags=(
                        ["plan", "time_boxed"]
                        if self._supports_plan_title(research, profile)
                        else ["time_boxed", "education", "curiosity"]
                    ),
                ),
                self._candidate(
                    title=(
                        f"Stop Following Bad {display_topic} Advice"
                        if self._supports_plan_title(research, profile)
                        else self._truth_title(display_topic, research)
                    ),
                    angle="contrarian correction",
                    research=research,
                    matched_search_intent=self._find_intent(search_intents, "best strategy"),
                    audience_pain=self._pick_pain(audience_pains, 2),
                    source_inspiration=self._source("offline_template", "Contrarian title pattern."),
                    differentiation_note="Creates curiosity by replacing bad advice with a better rule.",
                    evidence_strength=self._evidence_strength(youtube_insights, "offline"),
                    difficulty="hard",
                    candidate_tags=["myth", "contrarian"],
                ),
                self._candidate(
                    title=self._education_title(display_topic, research),
                    angle="simple operating system",
                    research=research,
                    matched_search_intent=self._find_intent(search_intents, "best strategy"),
                    audience_pain=self._pick_pain(audience_pains, 1),
                    source_inspiration=self._source("offline_template", "System-led operating idea."),
                    differentiation_note="Turns scattered advice into a repeatable process.",
                    evidence_strength=self._evidence_strength(youtube_insights, "offline"),
                    difficulty="easy",
                    candidate_tags=["system", "process"],
                ),
                self._candidate(
                    title=self._first_action_title(display_topic),
                    angle="step-by-step search intent",
                    research=research,
                    matched_search_intent=self._find_intent(search_intents, "how to"),
                    audience_pain=self._pick_pain(audience_pains, 0),
                    source_inspiration=self._source("offline_template", "First-action title pattern."),
                    differentiation_note="Focuses the promise on the first decision viewers need.",
                    evidence_strength=self._evidence_strength(youtube_insights, "offline"),
                    difficulty="easy",
                    candidate_tags=["how_to", "beginner"],
                ),
                self._candidate(
                    title=self._checklist_title(display_topic),
                    angle="simple operating system",
                    research=research,
                    matched_search_intent=self._find_intent(search_intents, "step by step"),
                    audience_pain=self._pick_pain(audience_pains, 3),
                    source_inspiration=self._source("offline_template", "Checklist packaging."),
                    differentiation_note="Makes the video feel practical and saveable.",
                    evidence_strength=self._evidence_strength(youtube_insights, "offline"),
                    difficulty="easy",
                    candidate_tags=["beginner", "system"],
                ),
            ]
        )

        for gap in opportunity_gaps[:2]:
            candidates.append(
                self._candidate(
                    title=self._title_from_gap(gap, display_topic),
                    angle=self._angle_from_gap(gap),
                    research=research,
                    matched_search_intent=self._find_intent(search_intents, "how to"),
                    audience_pain=self._pick_pain(audience_pains, 0),
                    source_inspiration=self._source("opportunity_gap", gap),
                    differentiation_note=gap,
                    evidence_strength=self._evidence_strength(youtube_insights, "gap"),
                    difficulty="medium",
                    candidate_tags=["gap"],
                )
            )

        return self._dedupe_candidates(candidates)[:12]

    def _candidate_from_best_opportunity(self, opportunity: dict, research: dict, profile: dict) -> dict:
        """Create the lead candidate from ResearchAgent's best market gap."""
        lane = opportunity.get("recommended_niche_lane", "education")
        title, angle, difficulty, tags = self._title_for_lane(lane, profile["display_topic"], research, profile)
        return self._candidate(
            title=title,
            angle=angle,
            research=research,
            matched_search_intent=self._find_intent(research.get("search_intents", []), lane.replace("_", " ")),
            audience_pain=self._pick_pain(research.get("audience_pains", []), 0),
            source_inspiration={
                "type": "best_research_opportunity",
                "opportunity": opportunity.get("opportunity", ""),
                "lane": lane,
                "evidence": opportunity.get("evidence", [])[:2],
            },
            differentiation_note=opportunity.get("opportunity", ""),
            evidence_strength="youtube_market_gap" if self._has_youtube(research) else "insufficient_youtube_evidence",
            difficulty=difficulty,
            candidate_tags=tags,
            market_score=opportunity.get("score", 0),
            gap_score=opportunity.get("score", 0),
            niche_lane=lane,
            pain_focus=self._pain_focus_for_lane(lane),
        )

    def _candidate_from_niche_lane(self, lane: dict, research: dict, profile: dict) -> dict:
        """Create a candidate around a scored niche lane."""
        lane_name = lane.get("niche_lane", "education")
        title, angle, difficulty, tags = self._title_for_lane(lane_name, profile["display_topic"], research, profile)
        return self._candidate(
            title=title,
            angle=angle,
            research=research,
            matched_search_intent=self._find_intent(research.get("search_intents", []), lane_name.replace("_", " ")),
            audience_pain=self._pick_pain(research.get("audience_pains", []), 0),
            source_inspiration={
                "type": "recommended_niche_lane",
                "lane": lane_name,
                "label": lane.get("label", ""),
                "score": lane.get("score", 0),
                "top_videos": lane.get("top_videos", [])[:2],
            },
            differentiation_note=lane.get("reason", ""),
            evidence_strength="youtube_niche_lane" if lane.get("video_count", 0) else "thin_youtube_lane",
            difficulty=difficulty,
            candidate_tags=tags,
            market_score=lane.get("score", 0),
            gap_score=lane.get("gap_score", 0),
            niche_lane=lane_name,
            pain_focus=self._pain_focus_for_lane(lane_name),
        )

    def _candidate_from_content_gap(self, gap: dict, research: dict, profile: dict) -> dict:
        """Create a candidate from a demand-with-weak-coverage signal."""
        lane = gap.get("niche_lane", "education")
        title, angle, difficulty, tags = self._title_for_lane(lane, profile["display_topic"], research, profile)
        return self._candidate(
            title=title,
            angle=angle,
            research=research,
            matched_search_intent=self._find_intent(research.get("search_intents", []), lane.replace("_", " ")),
            audience_pain=self._pick_pain(research.get("audience_pains", []), 0),
            source_inspiration={
                "type": "content_gap",
                "gap": gap.get("gap", ""),
                "coverage_quality": gap.get("coverage_quality", ""),
                "evidence": gap.get("evidence", [])[:2],
            },
            differentiation_note=gap.get("gap", ""),
            evidence_strength="youtube_content_gap" if self._has_youtube(research) else "insufficient_youtube_evidence",
            difficulty=difficulty,
            candidate_tags=tags + ["gap"],
            market_score=gap.get("demand_score", 0),
            gap_score=gap.get("gap_score", 0),
            niche_lane=lane,
            pain_focus=self._pain_focus_for_lane(lane),
        )

    def _candidate_from_pattern(self, pattern: dict, research: dict, profile: dict) -> dict | None:
        """Create a candidate that directly responds to a YouTube title pattern."""
        display_topic = profile["display_topic"]
        pattern_name = pattern.get("pattern", "")
        title, angle, difficulty, tags, niche_lane = self._pattern_title(
            pattern_name=pattern_name,
            display_topic=display_topic,
            research=research,
            profile=profile,
            examples=pattern.get("examples", []),
        )
        if not title:
            return None
        return self._candidate(
            title=title,
            angle=angle,
            research=research,
            matched_search_intent=self._find_intent(research.get("search_intents", []), pattern_name.replace("_", " ")),
            audience_pain=self._pick_pain(research.get("audience_pains", []), 0),
            source_inspiration={
                "type": "title_pattern",
                "pattern": pattern_name,
                "count": pattern.get("count", 0),
                "examples": pattern.get("examples", [])[:2],
            },
            differentiation_note=self._pick_gap(research.get("opportunity_gaps", []), "Adapts a visible YouTube title pattern."),
            evidence_strength="youtube_pattern",
            difficulty=difficulty,
            candidate_tags=tags,
            pattern_count=pattern.get("count", 0),
            market_score=pattern.get("avg_views_per_day", 0),
            niche_lane=niche_lane,
            pain_focus=self._pain_focus_for_pattern(pattern_name),
        )

    def _candidate_from_breakout(self, video: dict, research: dict, profile: dict) -> dict:
        """Create a candidate inspired by a breakout video without copying it."""
        display_topic = profile["display_topic"]
        title = video.get("title", "")
        lowered = title.lower()
        if "mistake" in lowered or "wrong" in lowered or "avoid" in lowered:
            candidate_title = self._mistake_title(display_topic)
            angle = "beginner mistakes"
            tags = ["mistakes"]
            difficulty = "medium"
        elif "day" in lowered or "week" in lowered or "month" in lowered:
            if self._supports_plan_title(research, profile):
                candidate_title = f"The First 30 Days of {display_topic}: What to Do First"
                angle = "time-boxed plan"
                tags = ["time_boxed", "plan"]
                difficulty = "easy"
            else:
                candidate_title = self._every_day_title(display_topic, research)
                angle = "curiosity gap" if self._is_health_topic(research) else "simple operating system"
                tags = ["time_boxed", "education"]
                difficulty = "medium"
        elif "stop" in lowered or "truth" in lowered or "actually" in lowered:
            candidate_title = self._truth_title(display_topic, research)
            angle = "contrarian correction"
            tags = ["contrarian"]
            difficulty = "hard"
        elif "how to" in lowered or "start" in lowered:
            candidate_title = self._how_to_title(display_topic, research, profile)
            angle = "step-by-step search intent"
            tags = ["how_to"]
            difficulty = "easy"
        else:
            candidate_title = self._education_title(display_topic, research)
            angle = "simple operating system"
            tags = ["education", "system"]
            difficulty = "medium"

        return self._candidate(
            title=candidate_title,
            angle=angle,
            research=research,
            matched_search_intent=self._find_intent(research.get("search_intents", []), "how to"),
            audience_pain=self._pick_pain(research.get("audience_pains", []), 1),
            source_inspiration={
                "type": "breakout_video",
                "title": title,
                "channel": video.get("channel_title", ""),
                "views_per_day": video.get("views_per_day", 0),
                "url": video.get("url", ""),
            },
            differentiation_note="Uses a proven breakout signal but reframes the promise for this audience.",
            evidence_strength="youtube_breakout",
            difficulty=difficulty,
            candidate_tags=tags,
            views_per_day=video.get("views_per_day", 0),
            views_per_subscriber=video.get("views_per_subscriber", 0),
            engagement_rate=video.get("engagement_rate", 0),
            comment_rate=video.get("comment_rate", 0),
            breakout_score=video.get("breakout_score", 0),
            niche_lane=self._lane_from_video(video),
            market_score=video.get("breakout_score", 0),
            pain_focus=self._pain_focus_for_video(video),
        )

    def _candidate_from_channel_outperformer(self, video: dict, research: dict, profile: dict) -> dict:
        """Create a candidate from a video that beat its channel size."""
        lane = self._lane_from_video(video)
        title, angle, difficulty, tags = self._title_for_lane(lane, profile["display_topic"], research, profile)
        return self._candidate(
            title=title,
            angle=angle,
            research=research,
            matched_search_intent=self._find_intent(research.get("search_intents", []), lane.replace("_", " ")),
            audience_pain=self._pick_pain(research.get("audience_pains", []), 1),
            source_inspiration={
                "type": "channel_outperformer",
                "title": video.get("title", ""),
                "channel": video.get("channel_title", ""),
                "views_per_subscriber": video.get("views_per_subscriber", 0),
                "url": video.get("url", ""),
            },
            differentiation_note="This angle beat normal channel expectations, so the idea may be carrying demand.",
            evidence_strength="youtube_channel_outperformer",
            difficulty=difficulty,
            candidate_tags=tags,
            views_per_day=video.get("views_per_day", 0),
            views_per_subscriber=video.get("views_per_subscriber", 0),
            engagement_rate=video.get("engagement_rate", 0),
            comment_rate=video.get("comment_rate", 0),
            breakout_score=video.get("breakout_score", 0),
            market_score=video.get("breakout_score", 0),
            niche_lane=lane,
            pain_focus=self._pain_focus_for_lane(lane),
        )

    def _candidate(
        self,
        title: str,
        angle: str,
        research: dict,
        matched_search_intent: str,
        audience_pain: str,
        source_inspiration: dict,
        differentiation_note: str,
        evidence_strength: str,
        difficulty: str,
        candidate_tags: list[str],
        pattern_count: int = 0,
        views_per_day: int = 0,
        views_per_subscriber: float = 0,
        engagement_rate: float = 0,
        comment_rate: float = 0,
        breakout_score: int = 0,
        market_score: float = 0,
        gap_score: float = 0,
        niche_lane: str = "",
        pain_focus: str = "",
    ) -> dict:
        """Normalize candidate metadata before scoring."""
        pain_signal = self._matched_pain_signal(
            research=research,
            angle=angle,
            candidate_tags=candidate_tags,
            niche_lane=niche_lane,
            pain_focus=pain_focus,
            fallback_text=audience_pain,
        )
        title = self._title_for_pain(
            title=title,
            angle=angle,
            pain_signal=pain_signal,
            research=research,
            candidate_tags=candidate_tags,
            niche_lane=niche_lane,
        )
        return {
            "title": self._clean_title(title),
            "angle": angle,
            "matched_search_intent": matched_search_intent,
            "audience_pain": pain_signal["pain"],
            "audience_pain_category": pain_signal["category"],
            "audience_pain_topic": pain_signal["topic"],
            "audience_pain_signal_score": pain_signal["score"],
            "pain_match_reason": pain_signal["reason"],
            "source_inspiration": source_inspiration,
            "differentiation_note": differentiation_note,
            "evidence_strength": evidence_strength,
            "difficulty": difficulty,
            "candidate_tags": candidate_tags,
            "pattern_count": pattern_count,
            "views_per_day": views_per_day,
            "views_per_subscriber": views_per_subscriber,
            "engagement_rate": engagement_rate,
            "comment_rate": comment_rate,
            "breakout_score": breakout_score,
            "market_score": market_score,
            "gap_score": gap_score,
            "niche_lane": niche_lane,
            "pain_focus": pain_focus,
            "has_youtube_evidence": self._has_youtube(research),
        }

    def _score_breakdown(self, candidate: dict, research: dict, profile: dict) -> dict:
        """Score one idea using the agreed demand + fit weighting."""
        return {
            "youtube_demand": self._youtube_demand_score(candidate, research),
            "audience_fit": self._audience_fit_score(candidate, research, profile),
            "differentiation_gap": self._differentiation_score(candidate),
            "packaging_strength": self._packaging_score(candidate),
            "feasibility": self._feasibility_score(candidate),
            "freshness_evidence": self._freshness_score(candidate, research),
        }

    def _youtube_demand_score(self, candidate: dict, research: dict) -> int:
        if candidate["has_youtube_evidence"]:
            if candidate["evidence_strength"] == "partial_youtube_evidence":
                return 6
            score = 12
            if candidate["evidence_strength"] == "youtube_breakout":
                score += min(candidate.get("views_per_day", 0) // 100, 10) + 8
            if candidate["evidence_strength"] in {
                "youtube_market_gap",
                "youtube_content_gap",
                "youtube_niche_lane",
                "youtube_channel_outperformer",
            }:
                score += min(int(candidate.get("market_score", 0) / 5), 14)
                score += min(int(candidate.get("gap_score", 0) / 10), 5)
            if candidate["evidence_strength"] == "youtube_pattern":
                score += min(candidate.get("pattern_count", 0) * 3, 10) + 4
                score += min(int(candidate.get("market_score", 0) / 500), 3)
            if set(candidate["candidate_tags"]) & self._pattern_names(research):
                score += 5
            if candidate.get("views_per_subscriber", 0) >= 1:
                score += 3
            if candidate.get("breakout_score", 0) >= 60:
                score += 4
            return min(score, self.SCORE_WEIGHTS["youtube_demand"])

        intents = set(research.get("topic_profile", {}).get("intents", ["general"]))
        tags = set(candidate["candidate_tags"])
        # Without YouTube evidence this is only a weak heuristic score. Keeping
        # it low prevents fallback ideas from looking like validated demand.
        score = 6
        if candidate["matched_search_intent"]:
            score += 3
        if "general" in intents:
            if tags & {"how_to", "audience", "beginner", "system"}:
                score += 3
            if tags & {"time_boxed", "plan"}:
                score -= 2
        else:
            if tags & intents:
                score += 5
            elif tags & {"time_boxed", "plan"} and "plan" not in intents:
                score -= 2
            elif tags & {"myth", "contrarian"} and "myth" not in intents:
                score -= 1
        return min(score, 14)

    def _audience_fit_score(self, candidate: dict, research: dict, profile: dict) -> int:
        score = 10
        audience = research.get("audience", "").lower()
        title = candidate["title"].lower()
        manual = research.get("manual_brief", {})
        manual_niche = manual.get("preferred_niche", "auto")
        lock_niche = bool(manual.get("lock_preferred_niche", False))
        if candidate["audience_pain"]:
            score += 5
        if candidate.get("audience_pain_signal_score", 0) >= 40:
            score += 2
        if "beginner" in audience or "beginner" in title:
            score += 3
        if profile.get("primary_intent") in candidate["candidate_tags"]:
            score += 2
        if manual_niche != "auto" and manual_niche == candidate.get("niche_lane"):
            score += 3
        elif manual_niche != "auto" and candidate.get("niche_lane") and manual_niche != candidate.get("niche_lane"):
            score -= 8 if lock_niche else 4
        if candidate.get("comment_rate", 0) >= 0.002:
            score += 2
        return max(0, min(score, self.SCORE_WEIGHTS["audience_fit"]))

    def _differentiation_score(self, candidate: dict) -> int:
        score = 7
        if candidate["differentiation_note"]:
            score += 5
        if candidate["evidence_strength"] in {
            "youtube_breakout",
            "youtube_pattern",
            "youtube_market_gap",
            "youtube_content_gap",
            "youtube_channel_outperformer",
        }:
            score += 2
        if candidate.get("gap_score", 0) >= 35:
            score += 3
        if candidate["angle"] in {"contrarian correction", "myths versus reality"}:
            score += 1
        return min(score, self.SCORE_WEIGHTS["differentiation_gap"])

    def _packaging_score(self, candidate: dict) -> int:
        title = candidate["title"]
        lowered = title.lower()
        score = 6
        if any(char.isdigit() for char in title):
            score += 3
        if ":" in title:
            score += 2
        if any(marker in lowered for marker in ("how to", "stop", "truth", "first", "mistakes", "without", "pov", "worth it")):
            score += 3
        if 35 <= len(title) <= 75:
            score += 1
        return min(score, self.SCORE_WEIGHTS["packaging_strength"])

    def _feasibility_score(self, candidate: dict) -> int:
        return {"easy": 10, "medium": 8, "hard": 6}.get(candidate["difficulty"], 7)

    def _freshness_score(self, candidate: dict, research: dict) -> int:
        if candidate["evidence_strength"] == "youtube_breakout":
            return 5
        if candidate["evidence_strength"] in {
            "youtube_pattern",
            "youtube_market_gap",
            "youtube_content_gap",
            "youtube_niche_lane",
            "youtube_channel_outperformer",
        }:
            return 4
        if self._has_youtube(research):
            return 3
        return 1

    def _quality_penalty(self, candidate: dict, research: dict, profile: dict) -> tuple[int, list[str]]:
        """Penalize candidates that score well numerically but read poorly."""
        title = candidate["title"]
        lowered = title.lower()
        notes = []
        penalty = 0
        manual = research.get("manual_brief", {})
        manual_niche = manual.get("preferred_niche", "auto")
        lock_niche = bool(manual.get("lock_preferred_niche", False))

        if manual_niche != "auto" and candidate.get("niche_lane") and manual_niche != candidate.get("niche_lane"):
            if lock_niche:
                penalty += 24
                notes.append(f"blocked down because it does not match locked niche '{manual_niche}'")
            else:
                penalty += 8
                notes.append(f"does not match preferred niche '{manual_niche}'")

        if self._awkward_title_for_topic(title, research, profile):
            penalty += 15
            notes.append("title wording does not fit the topic type")

        if "moves worth testing" in lowered:
            penalty += 14
            notes.append("generic filler phrase")

        if "first 30 days of" in lowered and not self._supports_plan_title(research, profile):
            penalty += 18
            notes.append("time-boxed plan does not fit this topic")

        if lowered.startswith("how to start ") and not self._supports_plan_title(research, profile):
            penalty += 12
            notes.append("start/how-to wording feels unnatural for this topic")

        if self._source_inspiration_has_low_fit(candidate.get("source_inspiration", {}), research):
            penalty += 10
            notes.append("source inspiration appears weakly related to the intended topic")

        if not self._title_mentions_context(title, research) and self._is_health_topic(research):
            penalty += 4
            notes.append("health/nutrition context is not clear in the title")

        return min(penalty, 35), notes

    def _awkward_title_for_topic(self, title: str, research: dict, profile: dict) -> bool:
        lowered = title.lower()
        subject = profile.get("display_topic", research.get("topic", "")).lower()
        if not subject:
            return False
        object_topic = not self._supports_plan_title(research, profile)
        if object_topic and any(
            phrase in lowered
            for phrase in (
                f"start {subject}",
                f"first 30 days of {subject}",
                f"{subject} moves",
                f"with {subject}: a simple plan",
            )
        ):
            return True
        return False

    def _source_inspiration_has_low_fit(self, source: dict, research: dict) -> bool:
        """Catch source examples that are statistically strong but semantically noisy."""
        text = " ".join(self._source_text_parts(source))
        if not text:
            return False
        lowered = text.lower()
        if self._non_ascii_ratio(text) > 0.35:
            return True
        manual = research.get("manual_brief", {})
        excludes = [
            item.lower()
            for item in manual.get("exclude_keywords", []) + manual.get("hard_exclude_keywords", [])
        ]
        if any(exclude and exclude in lowered for exclude in excludes):
            return True
        if "iceapple" in lowered and research.get("topic", "").lower() in {"apple", "apples"}:
            return True
        return False

    def _source_text_parts(self, value: Any) -> list[str]:
        """Pull readable evidence text from nested source metadata."""
        if isinstance(value, dict):
            parts = []
            for key, nested in value.items():
                if key in {"url", "views", "views_per_day", "score", "count"}:
                    continue
                parts.extend(self._source_text_parts(nested))
            return parts
        if isinstance(value, list):
            parts = []
            for item in value:
                parts.extend(self._source_text_parts(item))
            return parts
        if isinstance(value, str):
            return [value]
        return []

    def _matched_pain_signal(
        self,
        research: dict,
        angle: str,
        candidate_tags: list[str],
        niche_lane: str,
        pain_focus: str,
        fallback_text: str,
    ) -> dict:
        """Pick the viewer pain that best fits this specific idea.

        ResearchAgent now returns structured comment pain. IdeaAgent should not
        blindly reuse the first pain for every idea because that makes every
        concept feel like the same video. This scorer matches pain by category,
        detected topic, lane, and the candidate's angle.
        """
        structured = research.get("viewer_pains", [])
        if not structured:
            return self._fallback_pain_signal(fallback_text)

        preferred = self._pain_preferences(angle, candidate_tags, niche_lane, pain_focus)
        fallback_key = self._pain_key(fallback_text)
        scored = []
        for index, pain in enumerate(structured):
            text = pain.get("pain", "")
            category = pain.get("category", "general_pain")
            topic = self._pain_topic(text, category)
            score = int(pain.get("viewer_signal_score", 0))
            reason_parts = []

            if category in preferred:
                score += 35 - min(preferred.index(category) * 5, 20)
                reason_parts.append(f"matched category '{category}'")
            if topic in preferred:
                score += 35 - min(preferred.index(topic) * 5, 20)
                reason_parts.append(f"matched topic '{topic}'")
            if pain_focus and pain_focus in {category, topic}:
                score += 20
                reason_parts.append(f"matched pain focus '{pain_focus}'")
            if fallback_key and fallback_key == self._pain_key(text):
                score += 4
                reason_parts.append("matched fallback pain slot")

            scored.append((score, -index, pain, topic, reason_parts))

        score, _, pain, topic, reason_parts = max(scored, key=lambda item: (item[0], item[1]))
        reason = "; ".join(reason_parts) if reason_parts else "highest available viewer signal"
        return {
            "pain": pain.get("pain", ""),
            "category": pain.get("category", "general_pain"),
            "topic": topic,
            "score": score,
            "reason": reason,
        }

    def _fallback_pain_signal(self, pain: str) -> dict:
        """Return a compatible pain signal when research has no comment data."""
        return {
            "pain": pain or "",
            "category": "fallback",
            "topic": "fallback",
            "score": 0,
            "reason": "fallback audience pain",
        }

    def _pain_preferences(
        self,
        angle: str,
        candidate_tags: list[str],
        niche_lane: str,
        pain_focus: str,
    ) -> list[str]:
        """Choose the pain categories that fit a candidate's packaging."""
        preferences = []
        if pain_focus:
            preferences.append(pain_focus)

        tags = set(candidate_tags)
        if niche_lane == "goal_instruction" or "how_to" in tags:
            preferences.extend(["tax_or_withdrawal", "healthcare_or_insurance", "confusion", "content_request"])
        if niche_lane == "review" or angle == "review comparison":
            preferences.extend(["healthcare_or_insurance", "family_responsibility", "skepticism_or_fact_check"])
        if niche_lane == "education" or "education" in tags or "numbered_list" in tags:
            preferences.extend(["tax_or_withdrawal", "healthcare_or_insurance", "knowledge_gap", "family_responsibility"])
        if niche_lane == "random" or angle in {"curiosity gap", "contrarian correction", "myths versus reality"}:
            preferences.extend(["family_responsibility", "freedom_from_work", "skepticism_or_fact_check", "general_pain"])
        if "beginner" in tags:
            preferences.extend(["knowledge_gap", "confusion"])

        return self._dedupe_strings(preferences)

    def _pain_topic(self, pain: str, category: str) -> str:
        """Detect the practical issue hidden inside a comment."""
        lowered = pain.lower()
        if any(
            marker in lowered
            for marker in (
                "child",
                "children",
                "kid",
                "kids",
                "parent",
                "mom",
                "dad",
                "spouse",
                "partner",
                "sibling",
                "brother",
                "sister",
                "family",
                "responsib",
                "dependent",
            )
        ):
            return "family_responsibility"
        if any(marker in lowered for marker in ("healthcare", "insurance", "aca", "premium")):
            return "healthcare_or_insurance"
        if any(marker in lowered for marker in ("tax", "withdrawal", "roth", "401k", "capital gains", "income")):
            return "tax_or_withdrawal"
        if any(marker in lowered for marker in ("rat race", "corporate", "free man", "9-5", "job")):
            return "freedom_from_work"
        if any(marker in lowered for marker in ("school", "taught", "gatekeep", "information")):
            return "knowledge_gap"
        return category or "general_pain"

    def _pain_key(self, pain: str) -> str:
        return re.sub(r"[^a-z0-9]+", " ", (pain or "").lower()).strip()[:120]

    def _pain_focus_for_lane(self, lane: str) -> str:
        mapping = {
            "goal_instruction": "tax_or_withdrawal",
            "review": "healthcare_or_insurance",
            "education": "knowledge_gap",
            "random": "freedom_from_work",
            "pov_life_as": "personal_experience",
        }
        return mapping.get(lane, "")

    def _pain_focus_for_pattern(self, pattern: str) -> str:
        mapping = {
            "how_to": "healthcare_or_insurance",
            "numbered_list": "tax_or_withdrawal",
            "review": "healthcare_or_insurance",
            "contrarian": "family_responsibility",
            "time_boxed": "freedom_from_work",
            "beginner": "knowledge_gap",
            "curiosity": "freedom_from_work",
        }
        return mapping.get(pattern, "")

    def _pain_focus_for_video(self, video: dict) -> str:
        title = video.get("title", "").lower()
        if any(marker in title for marker in ("healthcare", "insurance", "aca")):
            return "healthcare_or_insurance"
        if any(marker in title for marker in ("tax", "withdrawal", "spend", "income")):
            return "tax_or_withdrawal"
        if any(marker in title for marker in ("truth", "harsh", "regret", "brutal")):
            return "family_responsibility"
        if any(marker in title for marker in ("job", "quit", "freedom", "passive")):
            return "freedom_from_work"
        return ""

    def _title_for_pain(
        self,
        title: str,
        angle: str,
        pain_signal: dict,
        research: dict,
        candidate_tags: list[str],
        niche_lane: str,
    ) -> str:
        """Sharpen generic titles with the viewer pain that made the idea useful."""
        if not self._is_retirement_topic(research):
            return title

        topic = self._topic_profile(research).get("display_topic", research.get("topic", "Early Retirement"))
        pain_topic = pain_signal.get("topic", "")
        tags = set(candidate_tags)
        lowered = title.lower()
        generic = any(
            phrase in lowered
            for phrase in (
                "how to make better decisions",
                "things to know",
                "what actually matters",
                "weird truth",
                "worth it",
            )
        )

        if pain_topic == "healthcare_or_insurance":
            if niche_lane == "goal_instruction" or "how_to" in tags:
                return "How to Retire Early Without Getting Crushed By Healthcare Costs"
            if angle == "review comparison":
                return f"Is {topic} Worth It After Healthcare Costs?"
            if angle in {"curiosity gap", "contrarian correction", "myths versus reality"}:
                return "The Healthcare Problem Most Early Retirement Videos Skip"
            return f"{topic} Explained: Healthcare Costs, ACA, And The Real Tradeoffs"

        if pain_topic == "tax_or_withdrawal":
            if niche_lane == "goal_instruction" or "how_to" in tags:
                return "The Early Retirement Tax And Withdrawal Checklist"
            if angle == "review comparison":
                return f"Is {topic} Worth It After Taxes And Withdrawals?"
            if "numbered_list" in tags:
                return "7 Early Retirement Money Traps Professionals Miss"
            return f"{topic} Explained: Taxes, Withdrawals, And Income Planning"

        if pain_topic == "family_responsibility":
            if niche_lane == "goal_instruction" or "how_to" in tags:
                return "The Early Retirement Checklist For Professionals With Family Responsibilities"
            if angle in {"review comparison", "contrarian correction", "curiosity gap"}:
                return f"Can You Really Retire Early With Family Responsibilities?"
            return f"{topic} When Family Responsibilities Change The Math"

        if pain_topic == "freedom_from_work":
            return "The Early Retirement Reality Check For Professionals Tired Of The Rat Race"

        if pain_topic == "knowledge_gap":
            return "The Early Retirement Lessons Nobody Teaches Professionals"

        if generic:
            return "The Early Retirement Checklist Most Professionals Forget"
        return title

    def _alternate_titles(self, candidate: dict, research: dict, profile: dict) -> list[str]:
        """Give the user a few ready-to-edit packaging options."""
        if not self._is_retirement_topic(research):
            return self._dedupe_strings([candidate["title"]])[:3]

        topic = profile.get("display_topic", research.get("topic", "Early Retirement"))
        pain_topic = candidate.get("audience_pain_topic") or self._pain_topic(
            candidate.get("audience_pain", ""),
            candidate.get("audience_pain_category", ""),
        )
        options = [candidate["title"]]
        if pain_topic == "healthcare_or_insurance":
            options.extend(
                [
                    "Can You Really Retire Early? The Healthcare Reality Check",
                    "How Healthcare Costs Can Break An Early Retirement Plan",
                    f"{topic}: The ACA And Insurance Problem Most People Miss",
                ]
            )
        elif pain_topic == "tax_or_withdrawal":
            options.extend(
                [
                    "The Early Retirement Tax And Withdrawal Checklist",
                    "Can You Retire Early Without Running Into Tax Problems?",
                    f"{topic}: The Income Plan Most Professionals Forget",
                ]
            )
        elif pain_topic == "family_responsibility":
            options.extend(
                [
                    "Can You Really Retire Early With Family Responsibilities?",
                    "The Early Retirement Math Changes When People Depend On You",
                    f"{topic}: The Family Reality Most FIRE Videos Skip",
                ]
            )
        elif pain_topic == "freedom_from_work":
            options.extend(
                [
                    "The Early Retirement Reality Check For Professionals Tired Of The Rat Race",
                    "What Early Retirement Actually Buys You Besides Free Time",
                    f"{topic}: Freedom, Tradeoffs, And The Real Cost",
                ]
            )
        else:
            options.extend(
                [
                    "The Early Retirement Checklist Most Professionals Forget",
                    f"{topic}: What Professionals Should Check First",
                    f"Can You Really Make {topic} Work?",
                ]
            )
        return self._dedupe_strings(options)[:4]

    def _diversify_ideas(self, sorted_ideas: list[dict], limit: int) -> list[dict]:
        """Keep high scores while avoiding repeated source/pain combinations."""
        if len(sorted_ideas) <= limit:
            return sorted_ideas

        selected = []
        deferred = []
        seen_sources = set()
        seen_pains = set()
        top_score = sorted_ideas[0].get("score", 0) if sorted_ideas else 0
        for idea in sorted_ideas:
            source_key = idea.get("source_diversity_key", "")
            pain_key = idea.get("audience_pain_topic") or idea.get("audience_pain_category", "")
            score = idea.get("score", 0)
            if not selected:
                selected.append(idea)
                seen_sources.add(source_key)
                seen_pains.add(pain_key)
                continue

            duplicate_source = source_key and source_key in seen_sources
            duplicate_pain = pain_key and pain_key in seen_pains
            close_enough = score >= max(top_score - 12, 75)
            if len(selected) < limit and close_enough and not (duplicate_source and duplicate_pain):
                selected.append(idea)
                seen_sources.add(source_key)
                seen_pains.add(pain_key)
            else:
                deferred.append(idea)

        for idea in deferred:
            if len(selected) >= limit:
                break
            selected.append(idea)
        return selected[:limit]

    def _source_diversity_key(self, source: dict) -> str:
        """Create a compact key used to avoid repeated evidence pockets."""
        source_type = source.get("type", "unknown")
        if source_type == "recommended_niche_lane":
            return f"lane:{source.get('lane', '')}"
        if source_type == "title_pattern":
            return f"pattern:{source.get('pattern', '')}"
        if source_type in {"breakout_video", "channel_outperformer"}:
            return f"video:{self._pain_key(source.get('title', ''))}"
        if source_type in {"content_gap", "best_research_opportunity"}:
            return f"gap:{source.get('lane', '')}:{self._pain_key(source.get('gap') or source.get('opportunity', ''))}"
        return f"{source_type}:{self._pain_key(str(source))}"

    def _why_ranked(self, idea: dict, research: dict) -> str:
        """Turn score numbers into a human-readable selection reason."""
        breakdown = idea.get("score_breakdown", {})
        reasons = []
        if breakdown.get("youtube_demand", 0) >= 30:
            reasons.append("strong YouTube demand")
        if idea.get("audience_pain"):
            topic = idea.get("audience_pain_topic") or idea.get("audience_pain_category", "viewer pain")
            reasons.append(f"matched viewer pain around {topic.replace('_', ' ')}")
        if breakdown.get("differentiation_gap", 0) >= 14:
            reasons.append("clear differentiation or gap signal")
        if breakdown.get("packaging_strength", 0) >= 12:
            reasons.append("strong title packaging")
        if idea.get("evidence_strength", "").startswith("youtube"):
            reasons.append(f"backed by {idea['evidence_strength'].replace('_', ' ')}")
        if idea.get("quality_penalty", 0):
            reasons.append(f"kept despite a {idea['quality_penalty']}-point quality penalty")

        if not reasons:
            reasons.append("it had the best total score across demand, fit, and feasibility")
        return "Ranked here because it has " + ", ".join(reasons[:4]) + "."

    def _is_retirement_topic(self, research: dict) -> bool:
        text = self._topic_text(research)
        return any(marker in text for marker in ("retire", "retirement", "fire", "401k", "roth ira"))

    def _title_mentions_context(self, title: str, research: dict) -> bool:
        lowered = title.lower()
        context_markers = (
            "health",
            "healthy",
            "benefit",
            "myth",
            "nutrition",
            "diet",
            "body",
            "eat",
            "tradeoff",
        )
        return any(marker in lowered for marker in context_markers)

    def _non_ascii_ratio(self, value: str) -> float:
        if not value:
            return 0
        return sum(1 for char in value if ord(char) > 127) / len(value)

    def _angle_for(self, name: str, angles: list[dict]) -> dict:
        for angle in angles:
            if angle["angle"] == name:
                return angle
        return self.FALLBACK_ANGLES.get(name, self.FALLBACK_ANGLES["simple operating system"])

    def _topic_profile(self, research: dict) -> dict:
        profile = research.get("topic_profile")
        if profile:
            return profile
        topic = research.get("topic", "")
        return {
            "raw_topic": topic,
            "normalized_topic": topic.lower().strip(),
            "subject": topic,
            "display_topic": self._display_topic(topic),
            "primary_intent": "general",
            "intents": ["general"],
        }

    def _evidence(self, research: dict) -> dict:
        youtube_insights = research.get("youtube_insights", {})
        return {
            "title_patterns": youtube_insights.get("strongest_title_patterns", []),
            "breakout_examples": youtube_insights.get("breakout_examples", [])[:3],
            "channel_outperformers": youtube_insights.get("channel_outperformers", [])[:3],
            "recommended_niche_lanes": youtube_insights.get("recommended_niche_lanes", [])[:3],
            "viewer_pains": youtube_insights.get("viewer_pains", [])[:3],
            "content_gaps": youtube_insights.get("likely_content_gaps", [])[:5],
            "repeated_title_terms": youtube_insights.get("repeated_title_terms", [])[:8],
            "repeated_title_phrases": youtube_insights.get("repeated_title_phrases", [])[:5],
        }

    def _viewer_payoff(self, angle: str, topic: str, display_topic: str) -> str:
        if angle == "beginner mistakes":
            return f"By the end, viewers know which {display_topic} mistakes to avoid first."
        if angle == "simple operating system":
            return f"By the end, viewers have a repeatable system for making progress with {display_topic}."
        if angle in {"myths versus reality", "contrarian correction"}:
            return f"By the end, viewers know which popular {display_topic} advice to ignore."
        if angle in {"first 30 days", "time-boxed plan"}:
            return f"By the end, viewers have a short first plan for {display_topic}."
        if angle == "step-by-step search intent":
            return f"By the end, viewers know how to take the first practical step with {display_topic}."
        if angle == "review comparison":
            return f"By the end, viewers know whether {display_topic} is worth their attention."
        if angle == "pov story":
            return f"By the end, viewers understand {display_topic} through an immersive point of view."
        if angle == "curiosity gap":
            return f"By the end, viewers know the surprising part of {display_topic} most videos miss."
        return f"By the end, viewers know a concrete next step for {topic}."

    def _hook_concept(self, angle: str, topic: str, audience: str, display_topic: str) -> str:
        if angle == "beginner mistakes":
            return f"Open by naming the common mistake {audience} make with {display_topic}."
        if angle == "simple operating system":
            return f"Open by contrasting random effort with a simple {display_topic} operating system."
        if angle in {"myths versus reality", "contrarian correction"}:
            return f"Open by challenging one popular belief about {display_topic}."
        if angle in {"first 30 days", "time-boxed plan"}:
            return f"Open with what to do in the first 30 days of {display_topic}."
        if angle == "step-by-step search intent":
            return f"Open with the first step {audience} should take with {display_topic}."
        if angle == "review comparison":
            return f"Open with the decision viewers are trying to make about {display_topic}."
        if angle == "pov story":
            return f"Open by dropping viewers into a vivid POV scenario around {display_topic}."
        if angle == "curiosity gap":
            return f"Open with a surprising fact or tension about {display_topic}."
        return f"Open with a specific viewer problem around {topic}."

    def _thumbnail_for(self, angle: str, display_topic: str) -> str:
        if angle == "beginner mistakes":
            return f"Split screen: 'Wrong Way' versus 'Smart Way' for {display_topic}."
        if angle == "simple operating system":
            return f"Clean checklist visual labeled '{display_topic} System'."
        if angle in {"myths versus reality", "contrarian correction"}:
            return "Big crossed-out myth with a simple replacement rule."
        if angle in {"first 30 days", "time-boxed plan"}:
            return "Calendar-style 30-day plan with one highlighted first step."
        if angle == "review comparison":
            return f"Two-column comparison visual: '{display_topic}' versus 'Better Choice'."
        if angle == "pov story":
            return f"POV scene card with a bold '{display_topic}' label."
        if angle == "curiosity gap":
            return f"Bold question mark beside a surprising {display_topic} visual."
        return f"Simple first-step visual for {display_topic}."

    def _title_from_gap(self, gap: str, display_topic: str) -> str:
        lowered = gap.lower()
        if "beginner" in lowered:
            return f"{display_topic} for Beginners: The Clear First Move"
        if "how-to" in lowered or "how to" in lowered:
            return f"How to Start {display_topic} Without Guessing"
        return f"The Specific {display_topic} Guide Most Videos Skip"

    def _mistake_title(self, display_topic: str) -> str:
        if display_topic.endswith("s"):
            return f"7 Mistakes {display_topic} Should Avoid"
        return f"7 {display_topic} Mistakes Beginners Should Avoid"

    def _first_action_title(self, display_topic: str) -> str:
        if display_topic.lower().startswith("making "):
            return f"What I Would Do First to Start {display_topic}"
        return f"What I Would Do First With {display_topic}"

    def _checklist_title(self, display_topic: str) -> str:
        if display_topic.lower().startswith("making "):
            return f"The Checklist Beginners Need for {display_topic}"
        return f"The {display_topic} Checklist Beginners Need"

    def _angle_from_gap(self, gap: str) -> str:
        lowered = gap.lower()
        if "beginner" in lowered:
            return "simple operating system"
        if "how-to" in lowered or "how to" in lowered:
            return "step-by-step search intent"
        if "review" in lowered or "worth" in lowered:
            return "review comparison"
        if "pov" in lowered:
            return "pov story"
        return "contrarian correction"

    def _title_for_lane(
        self,
        lane: str,
        display_topic: str,
        research: dict | None = None,
        profile: dict | None = None,
    ) -> tuple[str, str, str, list[str]]:
        """Map a research niche lane into a title, outline angle, and tags."""
        research = research or {}
        profile = profile or {}
        if lane == "pov_life_as":
            return (
                f"POV: Your Life As {display_topic}",
                "pov story",
                "medium",
                ["pov", "story", "curiosity"],
            )
        if lane == "goal_instruction":
            return (
                self._how_to_title(display_topic, research, profile),
                "step-by-step search intent",
                "easy",
                ["how_to", "goal_instruction", "beginner"],
            )
        if lane == "review":
            return (
                self._review_title(display_topic, research),
                "review comparison",
                "medium",
                ["review", "comparison"],
            )
        if lane == "random":
            return (
                self._curiosity_title(display_topic, research),
                "curiosity gap",
                "medium",
                ["curiosity", "random", "contrarian"],
            )
        return (
            self._education_title(display_topic, research),
            "simple operating system",
            "easy",
            ["education", "explained", "system"],
        )

    def _pattern_title(
        self,
        pattern_name: str,
        display_topic: str,
        research: dict,
        profile: dict,
        examples: list[str],
    ) -> tuple[str, str, str, list[str], str]:
        """Turn a YouTube title pattern into a title that fits this topic."""
        if pattern_name == "how_to":
            return (
                self._how_to_title(display_topic, research, profile),
                "step-by-step search intent",
                "easy",
                ["how_to", "goal_instruction"],
                "goal_instruction",
            )
        if pattern_name == "mistakes":
            return (
                self._mistake_title(display_topic),
                "beginner mistakes",
                "medium",
                ["mistake", "mistakes"],
                "education",
            )
        if pattern_name == "numbered_list":
            return (
                self._numbered_title(display_topic, research),
                "simple operating system",
                "easy",
                ["numbered_list", "education"],
                "education",
            )
        if pattern_name == "beginner":
            return (
                f"{display_topic} for Beginners: What Actually Matters",
                "simple operating system",
                "easy",
                ["beginner", "education"],
                "education",
            )
        if pattern_name == "contrarian":
            return (
                self._truth_title(display_topic, research),
                "contrarian correction",
                "hard",
                ["contrarian", "myth", "education"],
                "education",
            )
        if pattern_name == "time_boxed":
            if self._supports_plan_title(research, profile):
                return (
                    f"The First 30 Days of {display_topic}: A Simple Plan",
                    "time-boxed plan",
                    "easy",
                    ["time_boxed", "plan", "goal_instruction"],
                    "goal_instruction",
                )
            if self._examples_suggest_every_day(examples) or self._is_health_topic(research):
                return (
                    self._every_day_title(display_topic, research),
                    "curiosity gap",
                    "medium",
                    ["time_boxed", "education", "curiosity"],
                    "education",
                )
            return ("", "", "", [], "")
        if pattern_name == "review":
            return (
                self._review_title(display_topic, research),
                "review comparison",
                "medium",
                ["review", "comparison"],
                "review",
            )
        if pattern_name == "pov":
            return (
                f"POV: Your Life As {display_topic}",
                "pov story",
                "medium",
                ["pov", "story"],
                "pov_life_as",
            )
        if pattern_name == "curiosity":
            return (
                self._curiosity_title(display_topic, research),
                "curiosity gap",
                "medium",
                ["curiosity", "education"],
                "education",
            )
        return (
            self._education_title(display_topic, research),
            "simple operating system",
            "easy",
            ["education"],
            "education",
        )

    def _education_title(self, display_topic: str, research: dict) -> str:
        if self._is_health_topic(research):
            return f"{display_topic} Explained: Benefits, Myths, And What Actually Matters"
        return f"{display_topic} Explained: What Actually Matters"

    def _numbered_title(self, display_topic: str, research: dict) -> str:
        if self._is_health_topic(research):
            singular = self._singular_topic(display_topic)
            return f"7 {singular} Benefits Worth Knowing"
        if self._is_process_topic(research):
            return f"5 {display_topic} Steps Worth Testing First"
        return f"7 Things To Know About {display_topic}"

    def _review_title(self, display_topic: str, research: dict) -> str:
        if self._is_health_topic(research):
            return f"Are {display_topic} Actually Healthy? Benefits, Myths, And Tradeoffs"
        return f"Is {display_topic} Worth It? What Viewers Need to Know"

    def _truth_title(self, display_topic: str, research: dict) -> str:
        if self._is_health_topic(research):
            return f"The Truth About {display_topic}: Benefits, Myths, And What To Know"
        return f"The Truth About {display_topic}: What Actually Matters"

    def _curiosity_title(self, display_topic: str, research: dict) -> str:
        if self._is_health_topic(research):
            return f"What {display_topic} Actually Do To Your Body"
        return f"The Weird Truth About {display_topic}"

    def _every_day_title(self, display_topic: str, research: dict) -> str:
        if self._is_health_topic(research):
            return f"What Happens If You Eat {display_topic} Every Day?"
        return f"What Happens When {display_topic} Becomes A Daily Habit?"

    def _how_to_title(self, display_topic: str, research: dict, profile: dict) -> str:
        if self._is_health_topic(research):
            return f"How to Use {display_topic} in a Healthier Diet"
        if self._supports_plan_title(research, profile):
            return f"How to Start {display_topic} Without Guessing"
        return f"How to Make Better Decisions About {display_topic}"

    def _supports_plan_title(self, research: dict, profile: dict) -> bool:
        """Return whether start/plan titles make natural sense for the topic."""
        manual_niche = research.get("manual_brief", {}).get("preferred_niche", "auto")
        intents = set(profile.get("intents") or research.get("topic_profile", {}).get("intents", []))
        if manual_niche == "goal_instruction":
            return True
        if intents & {"plan", "how_to", "system", "beginner"}:
            return True
        topic_text = self._topic_text(research)
        return any(
            marker in topic_text
            for marker in (
                "make money",
                "start ",
                "build ",
                "grow ",
                "learn ",
                "tools plan",
                "strategy",
                "workflow",
                "beginner investors",
            )
        )

    def _is_process_topic(self, research: dict) -> bool:
        profile = research.get("topic_profile", {})
        return self._supports_plan_title(research, profile)

    def _is_health_topic(self, research: dict) -> bool:
        text = self._topic_text(research)
        return any(
            marker in text
            for marker in (
                "nutrition",
                "health",
                "healthy",
                "diet",
                "calorie",
                "benefit",
                "weight loss",
                "cholesterol",
                "diabetic",
                "glycemic",
                "cider vinegar",
                "fruit",
            )
        )

    def _examples_suggest_every_day(self, examples: list[str]) -> bool:
        text = " ".join(examples).lower()
        return any(marker in text for marker in ("per day", "a day", "every day", "daily"))

    def _topic_text(self, research: dict) -> str:
        profile = research.get("topic_profile", {})
        manual = research.get("manual_brief", {})
        terms = [
            research.get("topic", ""),
            profile.get("normalized_topic", ""),
            profile.get("topic_context", ""),
            manual.get("topic_context", ""),
            " ".join(manual.get("include_keywords", [])),
            " ".join(research.get("search_intents", [])),
        ]
        for item in research.get("youtube_insights", {}).get("repeated_title_terms", []):
            terms.append(item.get("term", ""))
        return " ".join(terms).lower()

    def _singular_topic(self, display_topic: str) -> str:
        if display_topic.endswith("ies"):
            return display_topic[:-3] + "y"
        if display_topic.endswith("s") and not display_topic.endswith("ss"):
            return display_topic[:-1]
        return display_topic

    def _lane_from_pattern(self, pattern: str) -> str:
        mapping = {
            "how_to": "goal_instruction",
            "time_boxed": "goal_instruction",
            "beginner": "goal_instruction",
            "review": "review",
            "pov": "pov_life_as",
            "curiosity": "random",
            "contrarian": "random",
        }
        return mapping.get(pattern, "education")

    def _lane_from_video(self, video: dict) -> str:
        """Infer a lane from query matches and title wording."""
        for match in video.get("query_matches", []):
            lane = match.get("niche_lane")
            if lane and lane != "auto":
                return lane
        title = video.get("title", "").lower()
        if any(marker in title for marker in ("pov", "life as", "day in the life")):
            return "pov_life_as"
        if any(marker in title for marker in ("review", "best", "vs", "worth it")):
            return "review"
        if any(marker in title for marker in ("how to", "tutorial", "guide", "step by step")):
            return "goal_instruction"
        if any(marker in title for marker in ("weird", "truth", "dark", "secret", "mystery")):
            return "random"
        return "education"

    def _has_youtube(self, research: dict) -> bool:
        return "youtube_data_api" in research.get("sources_used", [])

    def _find_intent(self, search_intents: list[str], marker: str) -> str:
        marker_clean = marker.lower().replace("_", " ")
        for intent in search_intents:
            if marker_clean in intent.lower():
                return intent
        return search_intents[0] if search_intents else ""

    def _pick_pain(self, audience_pains: list[str], index: int) -> str:
        if not audience_pains:
            return ""
        return audience_pains[index % len(audience_pains)]

    def _pick_gap(self, gaps: list[str], fallback: str) -> str:
        return gaps[0] if gaps else fallback

    def _source(self, source_type: str, note: str) -> dict:
        return {"type": source_type, "note": note}

    def _evidence_strength(self, youtube_insights: dict, fallback: str) -> str:
        if youtube_insights.get("has_youtube_evidence"):
            return "partial_youtube_evidence"
        return f"{fallback}_heuristic"

    def _pattern_names(self, research: dict) -> set[str]:
        return {pattern.get("pattern", "") for pattern in research.get("title_patterns", [])}

    def _audience_label(self, audience: str) -> str:
        label = re.sub(r"\s+", " ", audience.strip())
        return self._headline_case(label) if label else "Beginners"

    def _dedupe_candidates(self, candidates: list[dict]) -> list[dict]:
        seen = set()
        deduped = []
        for candidate in candidates:
            key = re.sub(r"[^a-z0-9]+", " ", candidate["title"].lower()).strip()
            if key in seen:
                variant = self._duplicate_title_variant(candidate, seen)
                if variant:
                    candidate = {**candidate, "title": variant}
                    key = re.sub(r"[^a-z0-9]+", " ", candidate["title"].lower()).strip()
            if not key or key in seen:
                continue
            seen.add(key)
            deduped.append(candidate)
        return deduped

    def _duplicate_title_variant(self, candidate: dict, seen: set[str]) -> str:
        """Keep useful duplicate candidates by giving them a distinct package."""
        pain_topic = candidate.get("audience_pain_topic", "")
        title = candidate.get("title", "")
        if "early retirement" not in title.lower():
            return ""

        options = []
        if pain_topic == "family_responsibility":
            options = [
                "The Early Retirement Math Changes When People Depend On You",
                "Early Retirement: The Family Reality Most FIRE Videos Skip",
                "Can Your Family Handle An Early Retirement Plan?",
                "Early Retirement Is Different When You Are The Provider",
            ]
        elif pain_topic == "healthcare_or_insurance":
            options = [
                "Can You Really Retire Early? The Healthcare Reality Check",
                "How Healthcare Costs Can Break An Early Retirement Plan",
                "Early Retirement: The ACA And Insurance Problem Most People Miss",
            ]
        elif pain_topic == "tax_or_withdrawal":
            options = [
                "Can You Retire Early Without Running Into Tax Problems?",
                "Early Retirement: The Income Plan Most Professionals Forget",
                "7 Early Retirement Money Traps Professionals Miss",
            ]
        elif pain_topic == "freedom_from_work":
            options = [
                "What Early Retirement Actually Buys You Besides Free Time",
                "Early Retirement: Freedom, Tradeoffs, And The Real Cost",
            ]
        else:
            options = [
                "The Early Retirement Checklist Most Professionals Forget",
                "Early Retirement: What Professionals Should Check First",
            ]

        for option in options:
            key = re.sub(r"[^a-z0-9]+", " ", option.lower()).strip()
            if key and key not in seen:
                return option
        return ""

    def _dedupe_strings(self, values: list[str]) -> list[str]:
        """Deduplicate strings while preserving their original order."""
        seen = set()
        deduped = []
        for value in values:
            key = re.sub(r"\s+", " ", str(value).lower()).strip()
            if not key or key in seen:
                continue
            seen.add(key)
            deduped.append(str(value))
        return deduped

    def _clean_title(self, title: str) -> str:
        title = re.sub(r"\s+", " ", title).strip()
        title = title.replace(" Myths Myths", " Myths")
        title = title.replace(" Plan Plan", " Plan")
        return title

    def _display_topic(self, topic: str) -> str:
        lowered = topic.lower()
        if lowered.startswith("myths about "):
            subject = topic[len("myths about "):].strip()
            return f"{self._headline_case(subject)} Myths" if subject else "Common Myths"
        if lowered.startswith("mistakes ") and lowered.endswith(" make"):
            subject = topic[len("mistakes "):-len(" make")].strip()
            return self._headline_case(subject) if subject else self._headline_case(topic)
        if lowered.startswith("30 day "):
            subject = topic[len("30 day "):].strip()
            if subject.lower().endswith(" plan"):
                subject = subject[:-len(" plan")].strip()
            return self._headline_case(subject) if subject else "30-Day Plan"
        if lowered.startswith("make money"):
            return self._headline_case(topic.replace("make money", "making money", 1))
        return self._headline_case(topic)

    def _headline_case(self, value: str) -> str:
        overrides = {"ai": "AI", "api": "API", "llm": "LLM", "seo": "SEO", "youtube": "YouTube"}
        parts = []
        for part in re.split(r"(\s+)", value.strip()):
            if not part or part.isspace():
                parts.append(part)
                continue
            lowered = part.lower()
            parts.append(overrides.get(lowered, lowered[:1].upper() + lowered[1:]))
        return "".join(parts)
