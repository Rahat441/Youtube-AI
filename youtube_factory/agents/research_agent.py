"""YouTube-first research agent.

ResearchAgent is the market scanner for the pipeline. Given a broad topic, it
uses YouTube evidence to answer: what subtopics exist, what titles are common,
which formats are overused, which videos outperform their channels, what viewer
comments reveal, and where demand exists with weak coverage.
"""

from __future__ import annotations

import re
from collections import Counter
from datetime import datetime
from typing import Any

from youtube_factory.sources.youtube_source import YouTubeDataSource


class ResearchAgent:
    """Build a YouTube market brief consumed by IdeaAgent.

    The agent no longer invents a full offline market brief. If YouTube data is
    missing, it returns an honest incomplete-research artifact with compatibility
    fields so the rest of the pipeline can still run for testing.
    """

    COMMON_TITLE_WORDS = {
        "a",
        "about",
        "after",
        "all",
        "and",
        "are",
        "best",
        "for",
        "from",
        "get",
        "has",
        "how",
        "into",
        "make",
        "new",
        "not",
        "the",
        "this",
        "to",
        "with",
        "you",
        "your",
    }

    TITLE_WORD_OVERRIDES = {
        "ai": "AI",
        "api": "API",
        "llm": "LLM",
        "seo": "SEO",
        "youtube": "YouTube",
    }

    # These are your channel lanes. The agent scores each lane from YouTube
    # evidence and recommends the lane with the best demand/gap balance.
    NICHE_LANES = {
        "pov_life_as": {
            "label": "POV Your Life As",
            "angle": "pov story",
            "query_templates": [
                "POV life as {topic}",
                "day in the life {topic}",
                "what it is like {topic}",
            ],
            "markers": ["pov", "life as", "day in the life", "what it is like"],
        },
        "education": {
            "label": "Education On Topic",
            "angle": "simple operating system",
            "query_templates": [
                "{topic} explained",
                "{topic} facts",
                "why {topic}",
            ],
            "markers": ["explained", "facts", "history", "science", "why", "myth"],
        },
        "goal_instruction": {
            "label": "Instructions To Achieve A Goal",
            "angle": "step-by-step search intent",
            "query_templates": [
                "how to {topic}",
                "{topic} tutorial",
                "{topic} step by step",
            ],
            "markers": ["how to", "tutorial", "guide", "step by step", "start"],
        },
        "review": {
            "label": "Review Of Product Or Service",
            "angle": "review comparison",
            "query_templates": [
                "{topic} review",
                "best {topic}",
                "{topic} vs",
            ],
            "markers": ["review", "best", "vs", "versus", "ranked", "worth it"],
        },
        "random": {
            "label": "Random Curiosity",
            "angle": "curiosity gap",
            "query_templates": [
                "{topic} weird facts",
                "the truth about {topic}",
                "{topic} mystery",
            ],
            "markers": ["weird", "truth", "dark", "secret", "mystery", "random"],
        },
    }

    RISKY_TOPIC_MARKERS = {
        "money": "Verify financial claims, income examples, and platform policy details.",
        "finance": "Verify financial claims and avoid presenting personal financial advice.",
        "invest": "Verify investment claims, risk language, and regulatory-sensitive statements.",
        "health": "Verify medical or nutrition claims with credible sources.",
        "diet": "Verify nutrition and health claims with credible sources.",
        "medical": "Verify medical claims and avoid diagnosis/treatment advice.",
        "law": "Verify legal claims and jurisdiction-specific rules.",
        "review": "Verify pricing, availability, product specs, and sponsorship language.",
    }

    def __init__(self, youtube_source: YouTubeDataSource | None = None):
        # Dependency injection keeps this testable. Tests can pass a fake source
        # with the same `collect()` shape instead of calling YouTube.
        self.youtube_source = youtube_source

    def run(
        self,
        topic: str,
        audience: str,
        style: str,
        source: str = "auto",
        max_results: int = 12,
        manual_brief: dict | None = None,
        comments_per_video: int = 4,
    ) -> dict:
        """Create the research artifact consumed by IdeaAgent.

        Args:
            topic: Raw topic or niche, such as "Apples".
            audience: Target viewer group.
            style: Intended video/channel style.
            source: `youtube`, `auto`, or `offline`. `offline` now means
                "do not request YouTube" rather than "invent a fake market".
            max_results: Max YouTube search results per API search.
            manual_brief: Optional human steering rules.
            comments_per_video: Top comments to sample for selected videos.
        """
        topic_clean = topic.strip()
        audience_clean = audience.strip() or "beginners"
        manual = self._normalize_manual_brief(manual_brief)
        query_plan = self._query_plan(topic_clean, manual)
        youtube_research = None
        source_errors = []

        # The research is YouTube-first. If data is unavailable, we keep going
        # with an explicit incomplete evidence status instead of pretending.
        if source in {"youtube", "auto"} and self.youtube_source:
            youtube_research = self.youtube_source.collect(
                topic=topic_clean,
                max_results=max_results,
                query_plan=query_plan,
                manual_brief=manual,
                comments_per_video=comments_per_video,
            )
            if not youtube_research.get("ok"):
                source_errors.append(
                    {
                        "source": "youtube",
                        "error": youtube_research.get("error", "Unknown YouTube source error."),
                    }
                )
        elif source in {"youtube", "auto"}:
            source_errors.append({"source": "youtube", "error": "No YouTubeDataSource configured."})

        youtube_ok = bool(youtube_research and youtube_research.get("ok"))
        videos = youtube_research.get("videos", []) if youtube_ok else []
        breakout_videos = youtube_research.get("breakout_videos", []) if youtube_ok else []
        channel_outperformers = youtube_research.get("channel_outperformers", []) if youtube_ok else []
        script_worthy_videos = youtube_research.get("script_worthy_videos", []) if youtube_ok else []
        longform_breakout_videos = youtube_research.get("longform_breakout_videos", []) if youtube_ok else []
        shortform_breakout_videos = youtube_research.get("shortform_breakout_videos", []) if youtube_ok else []
        format_stats = youtube_research.get("format_stats", {}) if youtube_ok else {}
        title_patterns = youtube_research.get("title_patterns", []) if youtube_ok else []
        comment_samples = youtube_research.get("comment_samples", []) if youtube_ok else []
        analysis_videos = self._analysis_videos(videos, script_worthy_videos, manual)

        topic_profile = self._topic_profile(topic_clean, audience_clean, style, manual)
        topic_clusters = self._topic_clusters(analysis_videos)
        viewer_pains = self._viewer_pains(comment_samples)
        viewer_pain_clusters = self._viewer_pain_clusters(viewer_pains)
        recommended_lanes = self._recommended_niche_lanes(analysis_videos, topic_clusters, manual)
        overused_angles = self._overused_angles(title_patterns, len(videos))
        content_gaps = self._content_gaps(
            topic=topic_clean,
            recommended_lanes=recommended_lanes,
            title_patterns=title_patterns,
            breakout_videos=breakout_videos,
            overused_angles=overused_angles,
        )
        best_opportunity = self._best_research_opportunity(recommended_lanes, content_gaps)
        claims_to_verify = self._fact_check_topics(topic_clean, analysis_videos, title_patterns)
        audience_pains = self._audience_pains(topic_clean, viewer_pains)
        search_intents = self._search_intents(query_plan, viewer_pains)
        content_angles = self._content_angles(recommended_lanes)
        youtube_market_stats = self._youtube_market_stats(youtube_research, videos, youtube_ok)
        youtube_insights = self._youtube_insights(
            videos=analysis_videos,
            title_patterns=title_patterns,
            breakout_videos=breakout_videos,
            channel_outperformers=channel_outperformers,
            viewer_pains=viewer_pains,
            content_gaps=content_gaps,
            recommended_lanes=recommended_lanes,
            viewer_pain_clusters=viewer_pain_clusters,
            format_insights=self._format_insights(format_stats, script_worthy_videos, videos),
            youtube_ok=youtube_ok,
        )

        sources_used = []
        if manual.get("has_manual_steering"):
            sources_used.append("manual_steering")
        if youtube_ok:
            sources_used.append("youtube_data_api")
        elif source == "offline":
            sources_used.append("youtube_not_requested")
        else:
            sources_used.append("youtube_unavailable")

        return {
            "agent": "ResearchAgent",
            "created_at": datetime.now().isoformat(),
            "topic": topic_clean,
            "audience": audience_clean,
            "style": style,
            "requested_source": source,
            "sources_used": sources_used,
            "source_errors": source_errors,
            "manual_brief": manual,
            "query_plan": query_plan,
            "topic_profile": topic_profile,
            "youtube_market_stats": youtube_market_stats,
            "topic_clusters": topic_clusters,
            "common_title_patterns": title_patterns,
            "title_patterns": title_patterns,
            "overused_angles": overused_angles,
            "competitor_videos": videos,
            "breakout_videos": breakout_videos,
            "channel_outperformers": channel_outperformers,
            "script_worthy_videos": script_worthy_videos,
            "longform_breakout_videos": longform_breakout_videos,
            "shortform_breakout_videos": shortform_breakout_videos,
            "format_insights": self._format_insights(format_stats, script_worthy_videos, videos),
            "viewer_pains": viewer_pains,
            "viewer_pain_clusters": viewer_pain_clusters,
            "audience_pains": audience_pains,
            "search_intents": search_intents,
            "content_angles": content_angles,
            "source_summary": self._source_summary(youtube_research, youtube_ok),
            "relevance_filter": self._relevance_filter(youtube_research, youtube_ok),
            "analysis_video_count": len(analysis_videos),
            "youtube_insights": youtube_insights,
            "content_gaps": content_gaps,
            "opportunity_gaps": [gap["gap"] for gap in content_gaps],
            "fact_check_topics": claims_to_verify,
            "claims_to_verify": [item["claim_area"] for item in claims_to_verify],
            "recommended_niche_lanes": recommended_lanes,
            "best_research_opportunity": best_opportunity,
            "notes": self._notes(source, youtube_ok, source_errors),
        }

    def _normalize_manual_brief(self, brief: dict | None) -> dict:
        """Normalize optional human steering into predictable keys."""
        brief = dict(brief or {})
        preferred_niche = brief.get("preferred_niche", "auto") or "auto"
        if preferred_niche not in {*self.NICHE_LANES, "auto"}:
            preferred_niche = "auto"
        content_type = self._normalize_choice(
            brief.get("content_type", "both"),
            allowed={"both", "shortform", "shorts", "midform", "longform", "scriptable"},
            fallback="both",
        )
        if content_type == "shorts":
            content_type = "shortform"
        language = self._normalize_choice(
            brief.get("language", "auto"),
            allowed={"auto", "english"},
            fallback="auto",
        )
        target_age = self._normalize_choice(
            brief.get("target_age", "general"),
            allowed={"general", "adult", "teens", "kids"},
            fallback="general",
        )

        normalized = {
            "topic_context": (brief.get("topic_context") or "").strip(),
            "preferred_niche": preferred_niche,
            "lock_preferred_niche": self._clean_bool(brief.get("lock_preferred_niche", False)),
            "language": language,
            "content_type": content_type,
            "target_age": target_age,
            "avoid_kids_content": self._clean_bool(brief.get("avoid_kids_content", target_age != "kids")),
            "include_keywords": self._clean_list(brief.get("include_keywords", [])),
            "must_include_keywords": self._clean_list(brief.get("must_include_keywords", [])),
            "exclude_keywords": self._clean_list(brief.get("exclude_keywords", [])),
            "hard_exclude_keywords": self._clean_list(brief.get("hard_exclude_keywords", [])),
            "seed_videos": self._clean_list(brief.get("seed_videos", [])),
            "seed_channels": self._clean_list(brief.get("seed_channels", [])),
            "favor": self._clean_list(brief.get("favor", [])),
            "avoid": self._clean_list(brief.get("avoid", [])),
            "fact_check_strictness": brief.get("fact_check_strictness", "normal") or "normal",
        }
        normalized["has_manual_steering"] = any(
            value
            for key, value in normalized.items()
            if key not in {
                "preferred_niche",
                "lock_preferred_niche",
                "language",
                "content_type",
                "target_age",
                "avoid_kids_content",
                "fact_check_strictness",
                "has_manual_steering",
            }
        ) or preferred_niche != "auto"
        normalized["has_manual_steering"] = normalized["has_manual_steering"] or language != "auto"
        normalized["has_manual_steering"] = normalized["has_manual_steering"] or content_type != "both"
        normalized["has_manual_steering"] = normalized["has_manual_steering"] or target_age != "general"
        normalized["has_manual_steering"] = normalized["has_manual_steering"] or normalized["avoid_kids_content"] != (target_age != "kids")
        normalized["has_manual_steering"] = normalized["has_manual_steering"] or normalized["lock_preferred_niche"]
        return normalized

    def _query_plan(self, topic: str, manual: dict) -> list[dict]:
        """Build the YouTube searches used by the source collector."""
        plan = [
            {
                "query": topic,
                "purpose": "base topic search",
                "niche_lane": "auto",
                "manual": False,
            }
        ]
        if manual["topic_context"]:
            plan.append(
                {
                    "query": f"{topic} {manual['topic_context']}",
                    "purpose": "manual topic context",
                    "niche_lane": "auto",
                    "manual": True,
                }
            )

        for keyword in manual["include_keywords"][:3]:
            plan.append(
                {
                    "query": f"{topic} {keyword}",
                    "purpose": "manual include keyword",
                    "niche_lane": "auto",
                    "manual": True,
                }
            )

        lanes = list(self.NICHE_LANES)
        if manual["preferred_niche"] != "auto":
            lanes = [manual["preferred_niche"]]

        # Add lane-specific searches so broad topics can split into real YouTube
        # clusters instead of assuming one interpretation.
        for lane in lanes:
            lane_config = self.NICHE_LANES[lane]
            query = lane_config["query_templates"][0].format(topic=topic)
            plan.append(
                {
                    "query": query,
                    "purpose": f"niche lane probe: {lane_config['label']}",
                    "niche_lane": lane,
                    "manual": manual["preferred_niche"] == lane,
                }
            )

        return self._dedupe_query_plan(plan)[:8]

    def _topic_profile(self, topic: str, audience: str, style: str, manual: dict) -> dict:
        """Create normalized topic metadata for downstream agents."""
        normalized = re.sub(r"\s+", " ", topic.lower()).strip()
        subject = self._topic_subject(topic)
        intents = self._topic_intents(normalized)
        return {
            "raw_topic": topic,
            "normalized_topic": normalized,
            "subject": subject,
            "display_topic": self._headline_case(subject),
            "primary_intent": intents[0],
            "intents": intents,
            "audience": audience,
            "style": style,
            "topic_context": manual["topic_context"],
            "preferred_niche": manual["preferred_niche"],
            "language": manual["language"],
            "content_type": manual["content_type"],
            "target_age": manual["target_age"],
        }

    def _topic_clusters(self, videos: list[dict]) -> list[dict]:
        """Group YouTube videos by the channel niche lanes they resemble."""
        clusters = []
        for lane, config in self.NICHE_LANES.items():
            lane_videos = [video for video in videos if lane in self._video_lanes(video)]
            if not lane_videos:
                continue
            clusters.append(
                {
                    "cluster": config["label"],
                    "niche_lane": lane,
                    "video_count": len(lane_videos),
                    "avg_views_per_day": self._average(video.get("views_per_day", 0) for video in lane_videos),
                    "avg_views_per_subscriber": round(
                        self._average(video.get("views_per_subscriber", 0) for video in lane_videos),
                        4,
                    ),
                    "avg_engagement_rate": round(
                        self._average(video.get("engagement_rate", 0) for video in lane_videos),
                        5,
                    ),
                    "avg_comment_rate": round(
                        self._average(video.get("comment_rate", 0) for video in lane_videos),
                        5,
                    ),
                    "top_videos": self._video_summaries(lane_videos[:3]),
                    "dominant_title_terms": self._repeated_title_terms(lane_videos)[:6],
                }
            )
        return sorted(clusters, key=lambda item: item["avg_views_per_day"], reverse=True)

    def _recommended_niche_lanes(
        self,
        videos: list[dict],
        clusters: list[dict],
        manual: dict,
    ) -> list[dict]:
        """Score each user-approved lane using YouTube demand and gap signals."""
        max_avg_views = max([cluster.get("avg_views_per_day", 0) for cluster in clusters] or [0])
        max_outperformance = max([cluster.get("avg_views_per_subscriber", 0) for cluster in clusters] or [0])
        total_videos = max(len(videos), 1)
        cluster_by_lane = {cluster["niche_lane"]: cluster for cluster in clusters}
        results = []

        for lane, config in self.NICHE_LANES.items():
            cluster = cluster_by_lane.get(lane, {})
            video_count = cluster.get("video_count", 0)
            demand_score = self._scale(cluster.get("avg_views_per_day", 0), max_avg_views, 35)
            outperformance_score = self._scale(
                cluster.get("avg_views_per_subscriber", 0),
                max_outperformance,
                25,
            )
            engagement_score = min(int(cluster.get("avg_engagement_rate", 0) * 1000), 15)
            density = video_count / total_videos
            density_penalty = int(density * 12)
            gap_score = max(demand_score + outperformance_score - density_penalty, 0)
            manual_score = 10 if manual["preferred_niche"] == lane else 0
            score = min(demand_score + outperformance_score + engagement_score + manual_score + min(gap_score, 15), 100)
            results.append(
                {
                    "niche_lane": lane,
                    "label": config["label"],
                    "score": score,
                    "demand_score": demand_score,
                    "outperformance_score": outperformance_score,
                    "engagement_score": engagement_score,
                    "competition_density": round(density, 3),
                    "coverage_quality": self._coverage_quality(cluster, density),
                    "gap_score": min(gap_score, 100),
                    "video_count": video_count,
                    "reason": self._lane_reason(config["label"], video_count, demand_score, gap_score, manual, lane),
                    "top_videos": cluster.get("top_videos", []),
                }
            )

        # If every lane has the same score, prefer the safer default order.
        # Education is the best no-evidence fallback for a script-first channel.
        fallback_order = {
            "education": 0,
            "goal_instruction": 1,
            "review": 2,
            "random": 3,
            "pov_life_as": 4,
        }
        return sorted(
            results,
            key=lambda item: (item["score"], -fallback_order.get(item["niche_lane"], 99)),
            reverse=True,
        )

    def _overused_angles(self, title_patterns: list[dict], video_count: int) -> list[dict]:
        """Flag title formats that appear often enough to need differentiation."""
        if not title_patterns or video_count <= 0:
            return []

        overused = []
        for pattern in title_patterns:
            count = pattern.get("count", 0)
            share = count / video_count
            if count >= 4 or share >= 0.35:
                overused.append(
                    {
                        "pattern": pattern.get("pattern", ""),
                        "count": count,
                        "share": round(share, 3),
                        "reason": "Common enough that a new video should add a sharper promise or fresher example.",
                        "examples": pattern.get("examples", [])[:3],
                    }
                )
        return overused

    def _content_gaps(
        self,
        topic: str,
        recommended_lanes: list[dict],
        title_patterns: list[dict],
        breakout_videos: list[dict],
        overused_angles: list[dict],
    ) -> list[dict]:
        """Find demand pockets where existing coverage looks beatable."""
        pattern_names = {pattern.get("pattern", "") for pattern in title_patterns}
        overused_names = {angle.get("pattern", "") for angle in overused_angles}
        gaps = []

        for lane in recommended_lanes[:3]:
            if lane["video_count"] == 0:
                continue
            weakness = "high demand with room for a more specific viewer promise"
            if lane["competition_density"] > 0.45:
                weakness = "crowded lane, needs a clearer audience or stronger hook"
            elif lane["gap_score"] >= 35:
                weakness = "strong demand compared with visible competition"
            gaps.append(
                {
                    "gap": f"{lane['label']} has YouTube demand for {topic}, but the next video needs {weakness}.",
                    "niche_lane": lane["niche_lane"],
                    "gap_score": lane["gap_score"],
                    "demand_score": lane["demand_score"],
                    "coverage_quality": lane["coverage_quality"],
                    "weakness": weakness,
                    "evidence": lane.get("top_videos", [])[:2],
                }
            )

        if "how_to" not in pattern_names:
            gaps.append(
                {
                    "gap": f"How-to packaging is not dominant for {topic}; a practical instruction angle may stand out.",
                    "niche_lane": "goal_instruction",
                    "gap_score": 25,
                    "demand_score": 0,
                    "coverage_quality": "undercovered",
                    "weakness": "few visible how-to title patterns",
                    "evidence": [],
                }
            )

        for pattern in sorted(overused_names):
            gaps.append(
                {
                    "gap": f"The {pattern} format is common, so avoid a generic version and add a specific twist.",
                    "niche_lane": self._lane_from_pattern(pattern),
                    "gap_score": 15,
                    "demand_score": 0,
                    "coverage_quality": "crowded",
                    "weakness": "overused title pattern",
                    "evidence": [],
                }
            )

        if breakout_videos:
            top = breakout_videos[0]
            gaps.append(
                {
                    "gap": f"Breakout signal: study '{top.get('title', '')}' without copying its packaging.",
                    "niche_lane": self._primary_lane_for_video(top),
                    "gap_score": top.get("breakout_score", 0),
                    "demand_score": min(top.get("views_per_day", 0) // 100, 35),
                    "coverage_quality": "proven demand",
                    "weakness": "needs original angle, not imitation",
                    "evidence": [self._video_summary(top)],
                }
            )

        return sorted(gaps, key=lambda item: (item["gap_score"], item["demand_score"]), reverse=True)[:8]

    def _best_research_opportunity(self, recommended_lanes: list[dict], content_gaps: list[dict]) -> dict:
        """Pick the single best opportunity to hand off to IdeaAgent."""
        top_lane = recommended_lanes[0] if recommended_lanes else {}
        top_gap = content_gaps[0] if content_gaps else {}
        return {
            "recommended_niche_lane": top_gap.get("niche_lane") or top_lane.get("niche_lane", "auto"),
            "lane_label": self.NICHE_LANES.get(top_gap.get("niche_lane") or top_lane.get("niche_lane", ""), {}).get(
                "label",
                top_lane.get("label", ""),
            ),
            "opportunity": top_gap.get("gap", top_lane.get("reason", "")),
            "score": max(top_gap.get("gap_score", 0), top_lane.get("score", 0)),
            "evidence": top_gap.get("evidence", top_lane.get("top_videos", [])),
        }

    def _viewer_pains(self, comment_samples: list[dict]) -> list[dict]:
        """Mine comments for questions, confusion, and explicit viewer needs."""
        pains = []
        markers = (
            "?",
            "how do",
            "how can",
            "what if",
            "confused",
            "struggle",
            "help",
            "wish",
            "can you",
            "please",
            "does this",
            "stuck",
            "worried",
            "afraid",
            "problem",
            "situation",
            "healthcare",
            "insurance",
            "aca",
            "premium",
            "tax",
            "withdrawal",
            "roth",
            "401k",
            "capital gains",
            "income",
        )
        for comment in comment_samples:
            text = re.sub(r"\s+", " ", comment.get("text", "")).strip()
            lowered = text.lower()
            if self._skip_comment_for_pain(comment, lowered):
                continue
            if not text or not any(marker in lowered for marker in markers):
                continue
            pains.append(
                {
                    "pain": self._shorten(text, 220),
                    "category": self._viewer_pain_category(lowered),
                    "source": "youtube_comment",
                    "video_title": comment.get("video_title", ""),
                    "author": comment.get("author", ""),
                    "viewer_signal_score": comment.get("viewer_signal_score", 0),
                    "comment_reasons": comment.get("comment_reasons", []),
                    "like_count": comment.get("like_count", 0),
                    "reply_count": comment.get("reply_count", 0),
                }
            )
        return sorted(
            pains,
            key=lambda item: (item["viewer_signal_score"], item["like_count"], item["reply_count"]),
            reverse=True,
        )[:10]

    def _skip_comment_for_pain(self, comment: dict, lowered_comment: str) -> bool:
        """Keep creator updates and promos out of audience pain."""
        if self._comment_identity(comment.get("author", "")) == self._comment_identity(
            comment.get("video_channel_title", "")
        ):
            return True
        promo_markers = (
            "subscribe",
            "hit the like",
            "like button",
            "download",
            "free ebook",
            "new video",
            "watch my",
            "youtu.be",
            "youtube.com",
            "http://",
            "https://",
            "link in",
            "join my",
            "course",
            "newsletter",
            "update:",
            "hot off the press",
        )
        return sum(1 for marker in promo_markers if marker in lowered_comment) >= 2

    def _viewer_pain_category(self, lowered_comment: str) -> str:
        """Classify a useful comment into the viewer need it reveals."""
        if any(marker in lowered_comment for marker in ("fake", "true", "proof", "source", "really", "actually")):
            return "skepticism_or_fact_check"
        if any(
            marker in lowered_comment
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
        if any(marker in lowered_comment for marker in ("healthcare", "insurance", "aca", "premium")):
            return "healthcare_or_insurance"
        if any(marker in lowered_comment for marker in ("tax", "withdrawal", "roth", "401k", "capital gains", "income")):
            return "tax_or_withdrawal"
        if any(marker in lowered_comment for marker in ("confused", "don't understand", "doesn't make sense")):
            return "confusion"
        if any(marker in lowered_comment for marker in ("can you", "please", "make a video", "wish")):
            return "content_request"
        if "?" in lowered_comment or lowered_comment.startswith(("how", "what", "why", "when", "where")):
            return "question"
        if any(marker in lowered_comment for marker in ("i tried", "my", "worked", "didn't work", "struggle")):
            return "personal_experience"
        return "general_pain"

    def _comment_identity(self, value: str) -> str:
        return re.sub(r"[^a-z0-9]+", "", value.lower().lstrip("@"))

    def _viewer_pain_clusters(self, viewer_pains: list[dict]) -> list[dict]:
        """Summarize repeated comment categories for easier manual review."""
        grouped: dict[str, list[dict]] = {}
        for pain in viewer_pains:
            grouped.setdefault(pain.get("category", "general_pain"), []).append(pain)

        clusters = []
        for category, items in grouped.items():
            clusters.append(
                {
                    "category": category,
                    "count": len(items),
                    "top_examples": [item["pain"] for item in items[:3]],
                    "total_likes": sum(item.get("like_count", 0) for item in items),
                    "total_replies": sum(item.get("reply_count", 0) for item in items),
                }
            )
        return sorted(clusters, key=lambda item: (item["count"], item["total_likes"]), reverse=True)

    def _fact_check_topics(self, topic: str, videos: list[dict], title_patterns: list[dict]) -> list[dict]:
        """Create fact-check warnings from topic risk and YouTube evidence."""
        haystack = " ".join(
            [topic]
            + [video.get("title", "") for video in videos[:20]]
            + [video.get("description", "") for video in videos[:10]]
            + [pattern.get("pattern", "") for pattern in title_patterns]
        ).lower()
        checks = []
        for marker, warning in self.RISKY_TOPIC_MARKERS.items():
            if marker in haystack:
                checks.append(
                    {
                        "claim_area": warning,
                        "trigger": marker,
                        "priority": "high",
                    }
                )

        if any(word in haystack for word in ("truth", "myth", "secret", "dark")):
            checks.append(
                {
                    "claim_area": "Verify any contrarian or myth-busting claim before scripting it as fact.",
                    "trigger": "contrarian packaging",
                    "priority": "medium",
                }
            )

        if not checks:
            checks.append(
                {
                    "claim_area": f"Verify any concrete claims, dates, numbers, or product details related to {topic}.",
                    "trigger": "general publishing safety",
                    "priority": "normal",
                }
            )
        return checks

    def _audience_pains(self, topic: str, viewer_pains: list[dict]) -> list[str]:
        """Keep downstream compatibility while preserving evidence honesty."""
        if viewer_pains:
            return [pain["pain"] for pain in viewer_pains[:4]]
        return [
            f"No YouTube comment pain was collected for {topic}; validate viewer confusion manually before scripting.",
            "Use breakout titles and comment sections to identify the most specific viewer problem.",
        ]

    def _search_intents(self, query_plan: list[dict], viewer_pains: list[dict]) -> list[str]:
        """Use actual search probes first, then viewer questions when available."""
        intents = [item["query"] for item in query_plan[:6]]
        for pain in viewer_pains[:3]:
            if "?" in pain["pain"]:
                intents.append(pain["pain"])
        return self._dedupe_strings(intents)[:8]

    def _content_angles(self, recommended_lanes: list[dict]) -> list[dict]:
        """Convert lane recommendations into reusable angle metadata."""
        angles = [
            {
                "angle": "step-by-step search intent",
                "promise": "answer the practical how-to demand visible in YouTube results",
                "why_it_works": "instruction-led videos catch active search demand",
            },
            {
                "angle": "simple operating system",
                "promise": "turn the topic into a clear explanation viewers can follow",
                "why_it_works": "educational structure improves clarity and retention",
            },
            {
                "angle": "review comparison",
                "promise": "help viewers compare options and avoid the wrong choice",
                "why_it_works": "review framing works when buyers need a decision shortcut",
            },
            {
                "angle": "pov story",
                "promise": "make the topic feel immersive through a specific point of view",
                "why_it_works": "POV framing creates narrative curiosity",
            },
            {
                "angle": "curiosity gap",
                "promise": "surface a surprising detail or overlooked story",
                "why_it_works": "curiosity formats are useful when the topic is broad or entertaining",
            },
            {
                "angle": "contrarian correction",
                "promise": "show what common advice gets wrong and replace it with a better rule",
                "why_it_works": "contrarian titles create tension when backed by evidence",
            },
        ]
        lane_order = [self.NICHE_LANES[item["niche_lane"]]["angle"] for item in recommended_lanes if item["niche_lane"] in self.NICHE_LANES]
        return sorted(angles, key=lambda item: lane_order.index(item["angle"]) if item["angle"] in lane_order else 99)

    def _youtube_market_stats(self, youtube_research: dict | None, videos: list[dict], youtube_ok: bool) -> dict:
        """Summarize the YouTube market without creative interpretation."""
        if not youtube_ok:
            return {
                "evidence_status": "missing_youtube_data",
                "message": "No YouTube stats were collected for this run.",
                "total_videos": 0,
            }
        summary = youtube_research.get("source_summary", {})
        return {
            "evidence_status": "youtube_data_collected",
            **summary,
            "top_breakout_score": max([video.get("breakout_score", 0) for video in videos] or [0]),
            "top_views_per_subscriber": max([video.get("views_per_subscriber", 0) for video in videos] or [0]),
        }

    def _youtube_insights(
        self,
        videos: list[dict],
        title_patterns: list[dict],
        breakout_videos: list[dict],
        channel_outperformers: list[dict],
        viewer_pains: list[dict],
        content_gaps: list[dict],
        recommended_lanes: list[dict],
        viewer_pain_clusters: list[dict],
        format_insights: dict,
        youtube_ok: bool,
    ) -> dict:
        """Compact summary for IdeaAgent scoring and human review."""
        return {
            "has_youtube_evidence": youtube_ok,
            "evidence_quality": self._evidence_quality(videos, viewer_pains),
            "strongest_title_patterns": [
                {
                    "pattern": pattern.get("pattern"),
                    "count": pattern.get("count", 0),
                    "avg_views_per_day": pattern.get("avg_views_per_day", 0),
                    "examples": pattern.get("examples", [])[:3],
                }
                for pattern in title_patterns[:6]
            ],
            "breakout_examples": self._video_summaries(breakout_videos[:5]),
            "channel_outperformers": self._video_summaries(channel_outperformers[:5]),
            "script_worthy_examples": format_insights.get("script_worthy_examples", []),
            "format_insights": format_insights,
            "repeated_title_terms": self._repeated_title_terms(videos),
            "repeated_title_phrases": self._repeated_title_phrases(videos),
            "viewer_pains": viewer_pains[:6],
            "viewer_pain_clusters": viewer_pain_clusters[:6],
            "likely_content_gaps": [gap["gap"] for gap in content_gaps[:6]],
            "recommended_niche_lanes": recommended_lanes[:5],
            "relevance_filter": self._relevance_summary(videos),
        }

    def _source_summary(self, youtube_research: dict | None, youtube_ok: bool) -> dict:
        if not youtube_research:
            return {"youtube": {"ok": False, "message": "YouTube source not requested."}}
        if not youtube_ok:
            return {"youtube": {"ok": False, "message": youtube_research.get("error", "")}}
        return {
            "youtube": {
                "ok": True,
                "cache_hit": youtube_research.get("cache_hit", False),
                **youtube_research.get("source_summary", {}),
            }
        }

    def _relevance_filter(self, youtube_research: dict | None, youtube_ok: bool) -> dict:
        """Expose the source filter report as a public audit section."""
        if not youtube_ok or not youtube_research:
            return {
                "version": "",
                "input_videos": 0,
                "kept_videos": 0,
                "rejected_videos": 0,
                "rejected_examples": [],
            }
        return youtube_research.get("relevance_filter", {})

    def _relevance_summary(self, videos: list[dict]) -> dict:
        """Compact relevance stats for IdeaAgent and human review."""
        if not videos:
            return {"average_score": 0, "high": 0, "medium": 0, "low": 0}
        tiers = Counter(video.get("relevance", {}).get("tier", "unknown") for video in videos)
        return {
            "average_score": round(
                self._average(video.get("relevance", {}).get("score", 0) for video in videos),
                2,
            ),
            "high": tiers.get("high", 0),
            "medium": tiers.get("medium", 0),
            "low": tiers.get("low", 0),
        }

    def _analysis_videos(
        self,
        videos: list[dict],
        script_worthy_videos: list[dict] | None = None,
        manual: dict | None = None,
    ) -> list[dict]:
        """Choose the videos that should drive strategy, not just appear in audit.

        For this project, the final product is a script. If enough midform or
        longform videos exist, they teach better structure than Shorts. If not,
        the agent falls back to high-relevance videos so broad topics still work.
        """
        manual = manual or {}
        script_worthy_videos = script_worthy_videos or []
        if manual.get("content_type") in {"longform", "midform", "scriptable"} and script_worthy_videos:
            return script_worthy_videos
        if len(script_worthy_videos) >= 5:
            return script_worthy_videos
        strong_fit = [
            video for video in videos
            if video.get("relevance", {}).get("score", 0) >= 65
        ]
        return strong_fit if len(strong_fit) >= 5 else videos

    def _format_insights(
        self,
        format_stats: dict,
        script_worthy_videos: list[dict],
        all_videos: list[dict],
    ) -> dict:
        """Explain whether the topic is script-friendly or mostly Shorts-driven."""
        if not format_stats:
            return {
                "dominant_format": "unknown",
                "script_worthy_count": 0,
                "script_worthy_examples": [],
                "note": "No duration data was available.",
            }

        dominant = format_stats.get("dominant_format", "unknown")
        script_worthy_count = format_stats.get("script_worthy_count", len(script_worthy_videos))
        if script_worthy_count >= 5:
            note = "Enough midform/longform evidence exists to guide a script."
        elif dominant == "shortform":
            note = "The topic appears Shorts-heavy; use viral hooks carefully and validate longform structure manually."
        else:
            note = "Duration evidence is thin; review competitor videos manually before scripting."

        return {
            "dominant_format": dominant,
            "shortform_share": format_stats.get("shortform_share", 0),
            "script_worthy_count": script_worthy_count,
            "total_videos": len(all_videos),
            "by_format": {
                key: value
                for key, value in format_stats.items()
                if isinstance(value, dict)
            },
            "script_worthy_examples": self._video_summaries(script_worthy_videos[:5]),
            "note": note,
        }

    def _notes(self, source: str, youtube_ok: bool, source_errors: list[dict]) -> list[str]:
        if youtube_ok:
            return [
                "Research is based on YouTube search, video statistics, channel statistics, and sampled comments.",
                "Use fact_check_topics before scripting any concrete claims.",
            ]
        if source == "offline":
            return [
                "YouTube research was not requested. This artifact is only a manual/query scaffold, not market evidence.",
                "Run with --research-source youtube or auto and a YOUTUBE_API_KEY to collect real stats.",
            ]
        return [
            "YouTube research was requested but unavailable, so market evidence is incomplete.",
            *(f"{error['source']}: {error['error']}" for error in source_errors),
        ]

    def _video_lanes(self, video: dict) -> set[str]:
        text = self._video_text(video)
        lanes = set()
        for lane, config in self.NICHE_LANES.items():
            if any(marker in text for marker in config["markers"]):
                lanes.add(lane)
        for match in video.get("query_matches", []):
            lane = match.get("niche_lane")
            if lane in self.NICHE_LANES:
                lanes.add(lane)
        return lanes or {"education"}

    def _primary_lane_for_video(self, video: dict) -> str:
        lanes = self._video_lanes(video)
        return sorted(lanes)[0] if lanes else "education"

    def _lane_from_pattern(self, pattern: str) -> str:
        mapping = {
            "how_to": "goal_instruction",
            "review": "review",
            "pov": "pov_life_as",
            "curiosity": "random",
            "contrarian": "random",
            "time_boxed": "goal_instruction",
        }
        return mapping.get(pattern, "education")

    def _coverage_quality(self, cluster: dict, density: float) -> str:
        if not cluster:
            return "not enough evidence"
        if density >= 0.45:
            return "crowded"
        if cluster.get("avg_views_per_subscriber", 0) >= 1:
            return "demand with possible weak coverage"
        if cluster.get("avg_comment_rate", 0) >= 0.002:
            return "engaged audience"
        return "moderate coverage"

    def _lane_reason(
        self,
        label: str,
        video_count: int,
        demand_score: int,
        gap_score: int,
        manual: dict,
        lane: str,
    ) -> str:
        if video_count == 0:
            return f"No clear YouTube cluster found for {label}."
        if manual["preferred_niche"] == lane:
            return f"Manual preference boosts {label}; YouTube found {video_count} matching videos."
        if gap_score >= 35:
            return f"{label} has demand and looks less saturated than the strongest competing lanes."
        if demand_score >= 20:
            return f"{label} has visible YouTube demand but needs a sharper differentiation."
        return f"{label} has some evidence, but demand is weaker than other lanes."

    def _evidence_quality(self, videos: list[dict], viewer_pains: list[dict]) -> str:
        if not videos:
            return "missing_youtube_data"
        if len(videos) >= 12 and viewer_pains:
            return "strong_youtube_evidence"
        if len(videos) >= 6:
            return "partial_youtube_evidence"
        return "thin_youtube_evidence"

    def _topic_subject(self, topic: str) -> str:
        """Remove obvious angle words so downstream titles avoid duplication."""
        subject = re.sub(r"\s+", " ", topic.strip())
        lowered = subject.lower()
        prefixes = [
            "myths about ",
            "truth about ",
            "how to start with ",
            "how to start ",
            "how to ",
            "step by step ",
            "mistakes to avoid with ",
            "mistakes to avoid ",
            "best strategy for ",
        ]
        for prefix in prefixes:
            if lowered.startswith(prefix):
                subject = subject[len(prefix):].strip()
                lowered = subject.lower()
                break
        if lowered.startswith("30 day "):
            subject = subject[len("30 day "):].strip()
            if subject.lower().endswith(" plan"):
                subject = subject[:-len(" plan")].strip()
        if lowered.startswith("make money"):
            subject = subject.replace("make money", "making money", 1)
        return subject or topic.strip()

    def _topic_intents(self, normalized_topic: str) -> list[str]:
        intents = []
        if any(word in normalized_topic for word in ("mistake", "wrong", "avoid", "stop")):
            intents.append("mistake")
        if any(word in normalized_topic for word in ("30", "day", "week", "month", "plan")):
            intents.append("plan")
        if any(word in normalized_topic for word in ("myth", "truth", "reality", "actually")):
            intents.append("myth")
        if "how to " in normalized_topic or "step by step" in normalized_topic:
            intents.append("how_to")
        if any(word in normalized_topic for word in ("review", "best", "vs")):
            intents.append("review")
        if any(word in normalized_topic for word in ("pov", "life as")):
            intents.append("pov")
        return intents or ["general"]

    def _video_summary(self, video: dict) -> dict:
        return {
            "title": video.get("title", ""),
            "channel": video.get("channel_title", ""),
            "url": video.get("url", ""),
            "relevance_score": video.get("relevance", {}).get("score", 0),
            "relevance_tier": video.get("relevance", {}).get("tier", ""),
            "relevance_reasons": video.get("relevance", {}).get("reasons", [])[:3],
            "relevance_penalties": video.get("relevance", {}).get("penalties", [])[:3],
            "duration_seconds": video.get("duration_seconds", 0),
            "format_bucket": video.get("format_bucket", ""),
            "views": video.get("view_count", 0),
            "views_per_day": video.get("views_per_day", 0),
            "views_per_subscriber": video.get("views_per_subscriber", 0),
            "collected_channel_median_views": video.get("collected_channel_median_views", 0),
            "collected_channel_outlier_score": video.get("collected_channel_outlier_score", 0),
            "like_rate": video.get("like_rate", 0),
            "comment_rate": video.get("comment_rate", 0),
            "engagement_rate": video.get("engagement_rate", 0),
            "breakout_score": video.get("breakout_score", 0),
        }

    def _video_summaries(self, videos: list[dict]) -> list[dict]:
        return [self._video_summary(video) for video in videos]

    def _repeated_title_terms(self, videos: list[dict]) -> list[dict]:
        counter = Counter()
        for video in videos:
            counter.update(self._title_words(video.get("title", "")))
        return [
            {"term": term, "count": count}
            for term, count in counter.most_common(12)
            if count >= 2
        ]

    def _repeated_title_phrases(self, videos: list[dict]) -> list[dict]:
        counter = Counter()
        for video in videos:
            words = self._title_words(video.get("title", ""))
            counter.update(f"{left} {right}" for left, right in zip(words, words[1:]))
        return [
            {"phrase": phrase, "count": count}
            for phrase, count in counter.most_common(8)
            if count >= 2
        ]

    def _title_words(self, title: str) -> list[str]:
        words = re.findall(r"[a-z0-9]+", title.lower())
        return [word for word in words if len(word) > 2 and word not in self.COMMON_TITLE_WORDS]

    def _video_text(self, video: dict) -> str:
        parts = [
            video.get("title", ""),
            video.get("description", ""),
            " ".join(video.get("tags", [])),
            " ".join(match.get("query", "") for match in video.get("query_matches", [])),
        ]
        return " ".join(parts).lower()

    def _headline_case(self, value: str) -> str:
        parts = []
        for part in re.split(r"(\s+)", value.strip()):
            if not part or part.isspace():
                parts.append(part)
                continue
            lowered = part.lower()
            parts.append(self.TITLE_WORD_OVERRIDES.get(lowered, lowered[:1].upper() + lowered[1:]))
        return "".join(parts)

    def _shorten(self, value: str, limit: int) -> str:
        value = re.sub(r"\s+", " ", value).strip()
        if len(value) <= limit:
            return value
        return value[:limit].rsplit(" ", 1)[0].strip() + "..."

    def _clean_list(self, value: Any) -> list[str]:
        if isinstance(value, str):
            value = [value]
        if not value:
            return []
        return [str(item).strip() for item in value if str(item).strip()]

    def _normalize_choice(self, value: Any, allowed: set[str], fallback: str) -> str:
        """Normalize a manual JSON option while keeping invalid values harmless."""
        normalized = str(value or fallback).strip().lower()
        return normalized if normalized in allowed else fallback

    def _clean_bool(self, value: Any) -> bool:
        """Accept real booleans plus common JSON/string spellings."""
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.strip().lower() in {"1", "true", "yes", "y", "on"}
        return bool(value)

    def _dedupe_query_plan(self, plan: list[dict]) -> list[dict]:
        seen = set()
        deduped = []
        for item in plan:
            key = re.sub(r"\s+", " ", item["query"].lower()).strip()
            if not key or key in seen:
                continue
            seen.add(key)
            deduped.append(item)
        return deduped

    def _dedupe_strings(self, values: list[str]) -> list[str]:
        seen = set()
        deduped = []
        for value in values:
            key = re.sub(r"\s+", " ", value.lower()).strip()
            if not key or key in seen:
                continue
            seen.add(key)
            deduped.append(value)
        return deduped

    def _scale(self, value: float, max_value: float, points: int) -> int:
        if max_value <= 0:
            return 0
        return int((value / max_value) * points)

    def _average(self, values: Any) -> float:
        values = list(values)
        if not values:
            return 0
        return sum(values) / len(values)
