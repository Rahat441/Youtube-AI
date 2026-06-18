"""YouTube Data API research source.

This module is intentionally low-level: it talks to YouTube, normalizes raw
video/channel/comment records, and calculates basic performance metrics. The
ResearchAgent is responsible for interpreting those metrics into creative
strategy.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from youtube_factory.core.env import load_dotenv
from youtube_factory.core.paths import slugify, write_json


class YouTubeDataSource:
    """Collect search results, video stats, channel stats, and comments."""

    SEARCH_ORDERS = ("relevance", "viewCount", "date")
    RELEVANCE_FILTER_VERSION = "topic_relevance_v4"
    SHORTFORM_MAX_SECONDS = 180
    LONGFORM_MIN_SECONDS = 240

    # These markers usually mean the result is about entertainment, games,
    # music, or kid-focused content rather than the intended research topic.
    NOISE_MARKERS = {
        "asmr",
        "cartoon",
        "dance",
        "gameplay",
        "lyrics",
        "minecraft",
        "movie",
        "music video",
        "nursery",
        "phonics",
        "prank",
        "roblox",
        "song",
        "toy",
        "toys",
    }

    KIDS_MARKERS = {
        "baby",
        "children",
        "for kids",
        "kid",
        "kids",
        "learn colors",
        "learning through play",
        "nursery",
        "phonics",
        "toddler",
        "toys",
    }

    FOOD_TOPICS = {
        "apple",
        "apples",
        "banana",
        "bananas",
        "fruit",
        "fruits",
        "vegetable",
        "vegetables",
        "veggie",
        "veggies",
    }

    FOOD_HEALTH_MARKERS = {
        "benefit",
        "calorie",
        "diabetes",
        "diet",
        "eat",
        "fiber",
        "glycemic",
        "health",
        "healthy",
        "nutrition",
        "nutrient",
        "protein",
        "vitamin",
        "weight loss",
    }

    FOOD_GROWING_MARKERS = {
        "agriculture",
        "farm",
        "farming",
        "garden",
        "gardening",
        "grow",
        "harvest",
        "harvesting",
        "hydroponic",
        "soil",
    }

    APPLE_BRAND_MARKERS = {
        "airpods",
        "apple event",
        "apple intelligence",
        "apple music",
        "apple tv",
        "apple watch",
        "ios",
        "iphone",
        "ipad",
        "macbook",
        "vision pro",
    }

    def __init__(
        self,
        api_key: str | None = None,
        cache_dir: Path | None = None,
        timeout_seconds: int = 20,
    ):
        load_dotenv()
        self.api_key = api_key or os.getenv("YOUTUBE_API_KEY")
        self.cache_dir = cache_dir
        self.timeout_seconds = timeout_seconds
        self.base_url = "https://www.googleapis.com/youtube/v3"
        self.ssl_context = self._ssl_context()

    def available(self) -> bool:
        """Return whether the source has a key configured."""
        return bool(self.api_key)

    def collect(
        self,
        topic: str,
        max_results: int = 12,
        query_plan: list[dict] | None = None,
        manual_brief: dict | None = None,
        comments_per_video: int = 4,
    ) -> dict[str, Any]:
        """Collect normalized YouTube evidence for a topic.

        Args:
            topic: Raw topic from the user.
            max_results: Max results per search request, clamped by YouTube's
                API rules.
            query_plan: Search queries prepared by ResearchAgent. Each item can
                include `query`, `purpose`, and `niche_lane`.
            manual_brief: Optional user steering rules such as include/exclude
                keywords.
            comments_per_video: Number of top comments to request for each
                breakout/outperforming video.
        """
        if not self.api_key:
            return {
                "source": "youtube",
                "ok": False,
                "error": "YOUTUBE_API_KEY is not configured.",
            }

        manual_brief = manual_brief or {}
        query_plan = self._normalized_query_plan(topic, query_plan)
        cache_path = self._cache_path(topic, max_results, query_plan, manual_brief, comments_per_video)
        if cache_path and cache_path.exists():
            with cache_path.open("r", encoding="utf-8") as file:
                cached = json.load(file)
            cached["cache_hit"] = True
            return cached

        search_results = self._collect_search_results(query_plan, max_results)
        if not search_results["ok"]:
            return search_results

        seed_video_ids = self._seed_video_ids(manual_brief.get("seed_videos", []))
        video_ids = self._dedupe([item["video_id"] for item in search_results["items"]] + seed_video_ids)
        stats = self._video_stats(video_ids)
        if not stats["ok"]:
            return stats

        channel_ids = self._dedupe(
            item.get("channel_id", "")
            for item in list(search_results["items"]) + list(stats["items"].values())
        )
        channels = self._channel_stats(channel_ids)
        if not channels["ok"]:
            return channels

        videos = self._merge_video_data(
            search_items=search_results["items"],
            stats_items=stats["items"],
            channel_items=channels["items"],
            seed_video_ids=seed_video_ids,
        )
        videos, relevance_filter = self._filter_videos(videos, topic, manual_brief)
        videos = self._score_videos(videos)
        strategic_videos = self._strategic_videos(videos)
        script_worthy_videos = self._script_worthy_videos(videos)
        format_stats = self._format_stats(videos)

        # Comments are quota-expensive, so we only collect them for videos that
        # already look strategically useful. For a script workflow, longform and
        # midform videos usually reveal better viewer questions than pure Shorts.
        comment_targets = self._comment_targets(script_worthy_videos or strategic_videos)
        comments = self._comment_threads(comment_targets, comments_per_video)
        if comments["ok"]:
            self._attach_comments(videos, comments["items"])

        result = {
            "source": "youtube",
            "ok": True,
            "cache_hit": False,
            "collected_at": datetime.now().isoformat(),
            "query": topic,
            "query_plan": query_plan,
            "max_results": max_results,
            "videos": videos,
            "breakout_videos": self._breakout_videos(strategic_videos),
            "channel_outperformers": self._channel_outperformers(strategic_videos),
            "script_worthy_videos": script_worthy_videos[:8],
            "longform_breakout_videos": self._breakout_videos(
                [video for video in strategic_videos if video.get("format_bucket") == "longform"]
            ),
            "shortform_breakout_videos": self._breakout_videos(
                [video for video in strategic_videos if video.get("format_bucket") == "shortform"]
            ),
            "title_patterns": self._title_patterns(strategic_videos),
            "comment_samples": self._comment_samples(videos),
            "source_summary": self._source_summary(videos, relevance_filter, format_stats),
            "relevance_filter": relevance_filter,
            "format_stats": format_stats,
        }

        if cache_path:
            write_json(cache_path, result)

        return result

    def _collect_search_results(self, query_plan: list[dict], max_results: int) -> dict[str, Any]:
        """Run a controlled set of searches and dedupe video IDs."""
        collected: dict[str, dict] = {}
        errors = []

        for query_index, query_item in enumerate(query_plan[:6]):
            query = query_item["query"]
            # Relevance and viewCount expose different market signals. Date is
            # useful for freshness, but only run it for the main query to save
            # API quota.
            orders = ("relevance", "viewCount", "date") if query_index == 0 else ("relevance", "viewCount")
            for order in orders:
                response = self._search_videos(
                    query=query,
                    max_results=max_results,
                    order=order,
                )
                if not response["ok"]:
                    errors.append(response.get("error", "Unknown YouTube search error."))
                    continue
                for item in response["items"]:
                    existing = collected.setdefault(item["video_id"], item)
                    existing.setdefault("query_matches", [])
                    existing["query_matches"].append(
                        {
                            "query": query,
                            "order": order,
                            "purpose": query_item.get("purpose", ""),
                            "niche_lane": query_item.get("niche_lane", ""),
                        }
                    )

        if not collected and errors:
            return {"source": "youtube_search", "ok": False, "error": errors[0]}

        return {
            "source": "youtube_search",
            "ok": True,
            "items": list(collected.values()),
            "errors": errors,
        }

    def _search_videos(self, query: str, max_results: int, order: str) -> dict[str, Any]:
        """Call `search.list` and keep the snippet fields useful for research."""
        params = {
            "part": "snippet",
            "q": query,
            "type": "video",
            "maxResults": max(1, min(max_results, 25)),
            "order": order,
            "key": self.api_key,
        }
        payload = self._get_json("/search", params)
        if not payload["ok"]:
            return payload

        items = []
        for rank, item in enumerate(payload["data"].get("items", []), 1):
            video_id = item.get("id", {}).get("videoId")
            snippet = item.get("snippet", {})
            if not video_id:
                continue
            items.append(
                {
                    "rank": rank,
                    "video_id": video_id,
                    "title": snippet.get("title", ""),
                    "description": snippet.get("description", ""),
                    "channel_id": snippet.get("channelId", ""),
                    "channel_title": snippet.get("channelTitle", ""),
                    "published_at": snippet.get("publishedAt", ""),
                    "thumbnail_url": self._thumbnail_url(snippet),
                    "query_matches": [],
                }
            )

        return {"source": "youtube_search", "ok": True, "items": items}

    def _video_stats(self, video_ids: list[str]) -> dict[str, Any]:
        """Call `videos.list` in chunks and collect public video metrics."""
        if not video_ids:
            return {"source": "youtube_videos", "ok": True, "items": {}}

        items: dict[str, dict] = {}
        for chunk in self._chunks(video_ids, 50):
            params = {
                "part": "snippet,statistics,contentDetails,status,topicDetails",
                "id": ",".join(chunk),
                "key": self.api_key,
            }
            payload = self._get_json("/videos", params)
            if not payload["ok"]:
                return payload

            for item in payload["data"].get("items", []):
                video_id = item.get("id", "")
                stats = item.get("statistics", {})
                snippet = item.get("snippet", {})
                status = item.get("status", {})
                content = item.get("contentDetails", {})
                items[video_id] = {
                    "video_id": video_id,
                    "title": snippet.get("title", ""),
                    "description": snippet.get("description", ""),
                    "channel_id": snippet.get("channelId", ""),
                    "channel_title": snippet.get("channelTitle", ""),
                    "published_at": snippet.get("publishedAt", ""),
                    "thumbnail_url": self._thumbnail_url(snippet),
                    "duration": content.get("duration", ""),
                    "caption": content.get("caption", ""),
                    "definition": content.get("definition", ""),
                    "licensed_content": content.get("licensedContent", False),
                    "tags": snippet.get("tags", []),
                    "category_id": snippet.get("categoryId", ""),
                    "topic_categories": item.get("topicDetails", {}).get("topicCategories", []),
                    "privacy_status": status.get("privacyStatus", ""),
                    "embeddable": status.get("embeddable", False),
                    "made_for_kids": status.get("madeForKids", False),
                    "view_count": self._to_int(stats.get("viewCount")),
                    "like_count": self._to_int(stats.get("likeCount")),
                    "comment_count": self._to_int(stats.get("commentCount")),
                }
        return {"source": "youtube_videos", "ok": True, "items": items}

    def _channel_stats(self, channel_ids: list[str]) -> dict[str, Any]:
        """Call `channels.list` so views can be normalized by channel size."""
        if not channel_ids:
            return {"source": "youtube_channels", "ok": True, "items": {}}

        items: dict[str, dict] = {}
        for chunk in self._chunks(channel_ids, 50):
            params = {
                "part": "snippet,statistics",
                "id": ",".join(chunk),
                "key": self.api_key,
            }
            payload = self._get_json("/channels", params)
            if not payload["ok"]:
                return payload

            for item in payload["data"].get("items", []):
                channel_id = item.get("id", "")
                stats = item.get("statistics", {})
                snippet = item.get("snippet", {})
                items[channel_id] = {
                    "channel_id": channel_id,
                    "channel_title": snippet.get("title", ""),
                    "channel_description": snippet.get("description", ""),
                    "channel_country": snippet.get("country", ""),
                    "channel_published_at": snippet.get("publishedAt", ""),
                    "channel_view_count": self._to_int(stats.get("viewCount")),
                    "subscriber_count": self._to_int(stats.get("subscriberCount")),
                    "hidden_subscriber_count": stats.get("hiddenSubscriberCount", False),
                    "channel_video_count": self._to_int(stats.get("videoCount")),
                }
        return {"source": "youtube_channels", "ok": True, "items": items}

    def _comment_threads(self, video_ids: list[str], comments_per_video: int) -> dict[str, Any]:
        """Collect a small sample of top-level comments for pain mining."""
        if not video_ids or comments_per_video <= 0:
            return {"source": "youtube_comments", "ok": True, "items": {}}

        items: dict[str, list[dict]] = {}
        for video_id in video_ids:
            params = {
                "part": "snippet",
                "videoId": video_id,
                "maxResults": max(1, min(comments_per_video, 20)),
                "order": "relevance",
                "textFormat": "plainText",
                "key": self.api_key,
            }
            payload = self._get_json("/commentThreads", params)
            if not payload["ok"]:
                # Comments are optional. A video may have disabled comments, so
                # we keep collecting instead of failing the whole research run.
                continue
            items[video_id] = []
            for item in payload["data"].get("items", []):
                snippet = item.get("snippet", {})
                top = snippet.get("topLevelComment", {}).get("snippet", {})
                text = top.get("textDisplay", "").strip()
                if not text:
                    continue
                items[video_id].append(
                    {
                        "text": text,
                        "like_count": self._to_int(top.get("likeCount")),
                        "author": top.get("authorDisplayName", ""),
                        "author_channel_id": top.get("authorChannelId", {}).get("value", ""),
                        "published_at": top.get("publishedAt", ""),
                        "updated_at": top.get("updatedAt", ""),
                        "reply_count": self._to_int(snippet.get("totalReplyCount")),
                    }
                )

        return {"source": "youtube_comments", "ok": True, "items": items}

    def _get_json(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        url = f"{self.base_url}{path}?{urllib.parse.urlencode(params)}"
        try:
            with urllib.request.urlopen(
                url,
                timeout=self.timeout_seconds,
                context=self.ssl_context,
            ) as response:
                return {"ok": True, "data": json.loads(response.read().decode("utf-8"))}
        except urllib.error.HTTPError as error:
            message = error.read().decode("utf-8", errors="replace")
            return {"source": "youtube", "ok": False, "error": f"HTTP {error.code}: {message}"}
        except ssl.SSLError as error:
            return {
                "source": "youtube",
                "ok": False,
                "error": (
                    "SSL certificate verification failed. Try `python3 -m pip install --upgrade certifi` "
                    f"or use a Python install with certificates configured. Details: {error}"
                ),
            }
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
            return {"source": "youtube", "ok": False, "error": str(error)}

    def _merge_video_data(
        self,
        search_items: list[dict],
        stats_items: dict[str, dict],
        channel_items: dict[str, dict],
        seed_video_ids: list[str],
    ) -> list[dict]:
        """Combine search snippets, video stats, and channel stats."""
        by_id = {item["video_id"]: dict(item) for item in search_items}
        for video_id in seed_video_ids:
            by_id.setdefault(video_id, {"video_id": video_id, "query_matches": [{"purpose": "seed_video"}]})

        videos = []
        for video_id, item in by_id.items():
            stats = stats_items.get(video_id, {})
            merged = {**item, **stats}
            channel = channel_items.get(merged.get("channel_id", ""), {})
            published_at = merged.get("published_at", "")
            view_count = merged.get("view_count", 0)
            duration_seconds = self._duration_seconds(merged.get("duration", ""))
            videos.append(
                {
                    **merged,
                    **channel,
                    "url": f"https://www.youtube.com/watch?v={video_id}",
                    "age_days": self._age_days(published_at),
                    "views_per_day": self._views_per_day(view_count, published_at),
                    "duration_seconds": duration_seconds,
                    "format_bucket": self._format_bucket(duration_seconds),
                    "comments": [],
                }
            )
        return videos

    def _filter_videos(
        self,
        videos: list[dict],
        topic: str,
        manual_brief: dict,
    ) -> tuple[list[dict], dict]:
        """Score topic fit and remove obvious false-positive search results."""
        kept = []
        rejected = []
        min_score = 45 if self._has_manual_context(manual_brief) else 38

        for video in videos:
            relevance = self._video_relevance(video, topic, manual_brief)
            video["relevance"] = relevance

            is_seed_video = any(
                match.get("purpose") == "seed_video"
                for match in video.get("query_matches", [])
            )
            if relevance["rejected"]:
                rejected.append(self._rejected_summary(video, relevance))
                continue
            if relevance["score"] < min_score and not is_seed_video:
                relevance["tier"] = "low"
                relevance["penalties"].append(f"below relevance threshold {min_score}")
                rejected.append(self._rejected_summary(video, relevance))
                continue

            kept.append(video)

        return kept, {
            "version": self.RELEVANCE_FILTER_VERSION,
            "min_score": min_score,
            "input_videos": len(videos),
            "kept_videos": len(kept),
            "rejected_videos": len(rejected),
            "rejected_examples": rejected[:12],
            "average_relevance_score": round(
                self._average(video["relevance"]["score"] for video in kept),
                2,
            ) if kept else 0,
        }

    def _video_relevance(self, video: dict, topic: str, manual_brief: dict) -> dict:
        """Return an audit-friendly relevance score for one YouTube result."""
        title = video.get("title", "")
        title_text = title.lower()
        tags_text = " ".join(video.get("tags", [])).lower()
        description_text = video.get("description", "").lower()
        channel_text = video.get("channel_title", "").lower()
        full_text = self._video_text(video)
        topic_terms = self._topic_terms(topic, manual_brief)
        context_terms = self._context_terms(manual_brief)
        # `include_keywords` remains a hard filter for compatibility with your
        # earlier workflow. `must_include_keywords` is an explicit alias you can
        # use when you want the brief to read more clearly.
        include_terms = [
            item.lower()
            for item in self._manual_list(manual_brief, "include_keywords")
            + self._manual_list(manual_brief, "must_include_keywords")
            if item
        ]
        exclude_terms = [
            item.lower()
            for item in self._manual_list(manual_brief, "exclude_keywords")
            + self._manual_list(manual_brief, "hard_exclude_keywords")
            if item
        ]
        reasons = []
        penalties = []
        score = 0
        rejected = False

        if any(term and term in full_text for term in exclude_terms):
            return {
                "score": 0,
                "tier": "rejected",
                "reasons": [],
                "penalties": ["matched manual exclude keyword"],
                "rejected": True,
            }

        content_type = manual_brief.get("content_type", "both")
        if not self._content_type_allowed(video.get("format_bucket", "unknown"), content_type):
            return {
                "score": 0,
                "tier": "rejected",
                "reasons": [],
                "penalties": [f"video format does not match requested content_type '{content_type}'"],
                "rejected": True,
            }

        if manual_brief.get("language") == "english" and self._non_ascii_ratio(title) > 0.25:
            return {
                "score": 0,
                "tier": "rejected",
                "reasons": [],
                "penalties": ["manual language is english but title appears mostly non-English"],
                "rejected": True,
            }

        if include_terms and not any(self._term_in_video(term, title_text, tags_text, description_text) for term in include_terms):
            return {
                "score": 0,
                "tier": "rejected",
                "reasons": [],
                "penalties": ["missing manual include keyword"],
                "rejected": True,
            }

        title_matches = [term for term in topic_terms if term in title_text]
        tag_matches = [term for term in topic_terms if term in tags_text]
        description_matches = [term for term in topic_terms if term in description_text]

        if title_matches:
            score += 30
            reasons.append("topic appears in title")
        if tag_matches:
            score += 18
            reasons.append("topic appears in tags")
        if description_matches:
            score += 9
            reasons.append("topic appears in description")
        if not (title_matches or tag_matches or description_matches):
            penalties.append("topic terms are not visible in title/tags/description")
            score -= 18

        for term in include_terms:
            if term in title_text:
                score += 18
                reasons.append(f"manual include '{term}' appears in title")
            elif term in tags_text:
                score += 12
                reasons.append(f"manual include '{term}' appears in tags")
            elif term in description_text:
                score += 6
                reasons.append(f"manual include '{term}' appears in description")

        context_hits = 0
        for term in context_terms:
            if term in title_text or term in tags_text:
                context_hits += 1
                score += 7
            elif term in description_text:
                context_hits += 1
                score += 3
        if context_hits:
            reasons.append("matches manual topic context")

        if any(match.get("niche_lane") not in {"", "auto", None} for match in video.get("query_matches", [])):
            score += 5
            reasons.append("came from a lane-specific search")

        if any(match.get("manual") for match in video.get("query_matches", [])):
            score += 4
            reasons.append("came from a manual search probe")

        if any(match.get("purpose") == "seed_video" for match in video.get("query_matches", [])):
            score += 35
            reasons.append("manual seed video")

        score, rejected = self._apply_relevance_penalties(
            score=score,
            rejected=rejected,
            topic=topic,
            title=title,
            channel_title=channel_text,
            full_text=full_text,
            manual_brief=manual_brief,
            penalties=penalties,
        )

        score = max(0, min(score, 100))
        if rejected:
            tier = "rejected"
        elif score >= 70:
            tier = "high"
        elif score >= 45:
            tier = "medium"
        else:
            tier = "low"

        return {
            "score": score,
            "tier": tier,
            "reasons": reasons[:8],
            "penalties": penalties[:8],
            "rejected": rejected,
        }

    def _apply_relevance_penalties(
        self,
        score: int,
        rejected: bool,
        topic: str,
        title: str,
        channel_title: str,
        full_text: str,
        manual_brief: dict,
        penalties: list[str],
    ) -> tuple[int, bool]:
        """Apply semantic noise rules after positive relevance signals."""
        topic_lower = topic.lower()
        title_lower = title.lower()
        title_channel_text = f"{title_lower} {channel_title.lower()}"

        if self._non_ascii_ratio(title) > 0.35:
            penalties.append("title appears to be mostly non-English")
            score -= 35

        if self._contains_marker(title_channel_text, self.NOISE_MARKERS):
            penalties.append("title/channel matched entertainment or unrelated-content marker")
            rejected = True
        elif self._contains_marker(full_text, self.NOISE_MARKERS):
            penalties.append("description/tags matched entertainment or unrelated-content marker")
            score -= 12

        audience_context = " ".join(
            [
                manual_brief.get("topic_context", ""),
                manual_brief.get("target_age", ""),
                " ".join(self._manual_list(manual_brief, "favor")),
                " ".join(self._manual_list(manual_brief, "avoid")),
            ]
        ).lower()
        allow_kids = manual_brief.get("target_age") == "kids" or "kid" in audience_context or "child" in audience_context
        if manual_brief.get("avoid_kids_content", True) and not allow_kids:
            kid_marker_count = self._marker_count(full_text, self.KIDS_MARKERS)
            if self._contains_marker(title_channel_text, self.KIDS_MARKERS):
                penalties.append("title/channel appears kid-focused while audience was not steered that way")
                rejected = True
            elif kid_marker_count >= 2:
                penalties.append("multiple kid-content markers found while audience was not steered that way")
                rejected = True
            elif kid_marker_count == 1:
                penalties.append("description/tags appear kid-focused while audience was not steered that way")
                score -= 12

        if topic_lower in {"apple", "apples"}:
            if any(marker in full_text for marker in self.APPLE_BRAND_MARKERS):
                penalties.append("apple brand/device result for food topic")
                rejected = True
            if "iceapple" in full_text or "ice apple" in title_lower:
                penalties.append("ice apple is a different food topic")
                score -= 30

        if self._is_food_topic(topic, manual_brief):
            has_health_context = any(marker in full_text for marker in self.FOOD_HEALTH_MARKERS)
            if any(marker in title_lower for marker in self.FOOD_GROWING_MARKERS) and not has_health_context:
                penalties.append("growing/gardening angle without nutrition or health context")
                score -= 12

        return score, rejected

    def _topic_terms(self, topic: str, manual_brief: dict) -> list[str]:
        """Build simple topic variants so singular/plural searches both match."""
        raw_terms = [topic.lower()]

        terms = []
        for term in raw_terms:
            term = re.sub(r"\s+", " ", str(term).lower()).strip()
            if not term:
                continue
            terms.append(term)
            if term.endswith("ies"):
                terms.append(term[:-3] + "y")
            elif term.endswith("es"):
                terms.append(term[:-2])
            elif term.endswith("s") and not term.endswith("ss"):
                terms.append(term[:-1])
            else:
                terms.append(term + "s")

        if topic.lower() in {"vegetable", "vegetables"}:
            terms.extend(["veggie", "veggies", "greens"])
        if topic.lower() in {"apple", "apples"}:
            terms.extend(["apple", "apples"])
        if "early retirement" in topic.lower():
            terms.extend(["retire early", "retiring early", "retired early", "fire"])
        return self._dedupe(terms)

    def _context_terms(self, manual_brief: dict) -> list[str]:
        """Use manual context as soft relevance evidence, not hard filters."""
        terms = []
        terms.extend(self._important_words(manual_brief.get("topic_context", "")))
        terms.extend(self._manual_list(manual_brief, "favor"))
        return self._dedupe(str(term).lower() for term in terms if str(term).strip())

    def _manual_list(self, manual_brief: dict, key: str) -> list[str]:
        """Accept both JSON lists and a single string for manual fields."""
        value = manual_brief.get(key, [])
        if isinstance(value, str):
            value = [value]
        if not value:
            return []
        return [str(item).strip() for item in value if str(item).strip()]

    def _important_words(self, value: str) -> list[str]:
        words = re.findall(r"[a-z0-9]+", value.lower())
        ignored = {"about", "and", "for", "from", "how", "the", "this", "with", "your"}
        return [word for word in words if len(word) > 3 and word not in ignored]

    def _term_in_video(
        self,
        term: str,
        title_text: str,
        tags_text: str,
        description_text: str,
    ) -> bool:
        term = term.lower()
        text = f"{title_text} {tags_text} {description_text}"
        return any(alias in text for alias in self._keyword_aliases(term))

    def _keyword_aliases(self, term: str) -> list[str]:
        """Let strict manual keywords match common wording variants."""
        aliases = [term]
        if term == "early retirement":
            aliases.extend(["retire early", "retiring early", "retired early", "financial independence retire early", "fire"])
        if term == "401k":
            aliases.extend(["401(k)", "401 k"])
        if term == "roth ira":
            aliases.extend(["roth"])
        return self._dedupe(aliases)

    def _content_type_allowed(self, format_bucket: str, requested: str) -> bool:
        """Map your manual content-type choice to duration buckets."""
        if requested in {"", "auto", "both"}:
            return True
        if requested in {"short", "shorts", "shortform"}:
            return format_bucket == "shortform"
        if requested in {"midform", "medium"}:
            return format_bucket == "midform"
        if requested in {"long", "longform"}:
            return format_bucket == "longform"
        if requested == "scriptable":
            return format_bucket in {"midform", "longform"}
        return True

    def _contains_marker(self, text: str, markers: set[str]) -> bool:
        """Match markers as words/phrases so `kid` does not match `kidney`."""
        for marker in markers:
            marker = marker.strip().lower()
            if not marker:
                continue
            if re.search(rf"(?<![a-z0-9]){re.escape(marker)}(?![a-z0-9])", text):
                return True
        return False

    def _marker_count(self, text: str, markers: set[str]) -> int:
        return sum(1 for marker in markers if self._contains_marker(text, {marker}))

    def _collected_channel_medians(self, videos: list[dict]) -> dict[str, int]:
        """Median views per channel within this collected sample only."""
        by_channel: dict[str, list[int]] = {}
        for video in videos:
            channel_id = video.get("channel_id", "")
            if not channel_id:
                continue
            by_channel.setdefault(channel_id, []).append(video.get("view_count", 0))
        return {channel_id: self._median(views) for channel_id, views in by_channel.items()}

    def _has_manual_context(self, manual_brief: dict) -> bool:
        return bool(
            manual_brief.get("topic_context")
            or manual_brief.get("include_keywords")
            or manual_brief.get("preferred_niche", "auto") != "auto"
        )

    def _is_food_topic(self, topic: str, manual_brief: dict) -> bool:
        text = " ".join(
            [
                topic,
                manual_brief.get("topic_context", ""),
                " ".join(self._manual_list(manual_brief, "include_keywords")),
                " ".join(self._manual_list(manual_brief, "must_include_keywords")),
            ]
        ).lower()
        return any(marker in text for marker in self.FOOD_TOPICS | self.FOOD_HEALTH_MARKERS)

    def _non_ascii_ratio(self, value: str) -> float:
        if not value:
            return 0
        return sum(1 for char in value if ord(char) > 127) / len(value)

    def _rejected_summary(self, video: dict, relevance: dict) -> dict:
        return {
            "title": video.get("title", ""),
            "channel": video.get("channel_title", ""),
            "score": relevance.get("score", 0),
            "penalties": relevance.get("penalties", [])[:4],
        }

    def _score_videos(self, videos: list[dict]) -> list[dict]:
        """Calculate normalized metrics used by ResearchAgent and IdeaAgent."""
        max_views_per_day = max([video.get("views_per_day", 0) for video in videos] or [0])
        max_views_per_subscriber = max([self._views_per_subscriber(video) for video in videos] or [0])
        collected_channel_medians = self._collected_channel_medians(videos)

        for video in videos:
            views = max(video.get("view_count", 0), 0)
            likes = max(video.get("like_count", 0), 0)
            comments = max(video.get("comment_count", 0), 0)
            channel_median = collected_channel_medians.get(video.get("channel_id", ""), 0)
            views_per_subscriber = self._views_per_subscriber(video)
            video["views_per_subscriber"] = round(views_per_subscriber, 4)
            video["collected_channel_median_views"] = channel_median
            video["collected_channel_outlier_score"] = round(views / channel_median, 2) if channel_median else 0
            video["like_rate"] = round(likes / views, 5) if views else 0
            video["comment_rate"] = round(comments / views, 5) if views else 0
            video["engagement_rate"] = round((likes + comments) / views, 5) if views else 0
            video["freshness_score"] = self._freshness_score(video.get("age_days", 0))
            video["breakout_score"] = self._breakout_score(
                video=video,
                max_views_per_day=max_views_per_day,
                max_views_per_subscriber=max_views_per_subscriber,
            )
        return sorted(videos, key=lambda item: item.get("breakout_score", 0), reverse=True)

    def _breakout_score(
        self,
        video: dict,
        max_views_per_day: int,
        max_views_per_subscriber: float,
    ) -> int:
        """Blend raw demand, channel-normalized demand, engagement, and freshness."""
        views_per_day = video.get("views_per_day", 0)
        views_per_subscriber = self._views_per_subscriber(video)
        demand = self._scale(views_per_day, max_views_per_day, 45)
        channel_outperformance = self._scale(views_per_subscriber, max_views_per_subscriber, 25)
        engagement = min(int(video.get("engagement_rate", 0) * 1000), 20)
        freshness = video.get("freshness_score", 0)
        relevance = video.get("relevance", {}).get("score", 100)
        collected_outlier = video.get("collected_channel_outlier_score", 0)
        relevance_adjustment = 0
        if relevance < 55:
            relevance_adjustment = -22
        elif relevance < 70:
            relevance_adjustment = -10
        elif relevance >= 85:
            relevance_adjustment = 5
        # This is only based on videos collected in the current run, so it is a
        # light boost rather than a hard truth about the channel's whole history.
        collected_outlier_boost = min(int(collected_outlier), 5) if collected_outlier >= 2 else 0
        return max(
            0,
            min(
                demand + channel_outperformance + engagement + freshness + relevance_adjustment + collected_outlier_boost,
                100,
            ),
        )

    def _title_patterns(self, videos: list[dict]) -> list[dict]:
        """Find title formats and attach average performance metrics."""
        patterns = {
            "how_to": ["how to", "tutorial", "guide", "step by step"],
            "mistakes": ["mistake", "wrong", "avoid"],
            "numbered_list": ["1", "2", "3", "4", "5", "7", "10"],
            "beginner": ["beginner", "start", "starting"],
            "contrarian": ["stop", "don't", "truth", "actually", "myth"],
            "time_boxed": ["day", "week", "month", "2026"],
            "review": ["review", "best", "vs", "versus", "ranked", "worth it"],
            "pov": ["pov", "life as", "day in the life"],
            "curiosity": ["why", "weird", "dark", "secret", "facts"],
        }
        results = []
        for pattern, markers in patterns.items():
            matches = [
                video for video in videos
                if any(marker in video.get("title", "").lower() for marker in markers)
            ]
            if matches:
                results.append(
                    {
                        "pattern": pattern,
                        "count": len(matches),
                        "examples": [video.get("title", "") for video in matches[:3]],
                        "avg_views_per_day": self._average(video.get("views_per_day", 0) for video in matches),
                        "avg_views_per_subscriber": round(
                            self._average(video.get("views_per_subscriber", 0) for video in matches),
                            4,
                        ),
                        "avg_engagement_rate": round(
                            self._average(video.get("engagement_rate", 0) for video in matches),
                            5,
                        ),
                    }
                )
        return sorted(results, key=lambda item: (item["count"], item["avg_views_per_day"]), reverse=True)

    def _source_summary(self, videos: list[dict], relevance_filter: dict, format_stats: dict) -> dict[str, Any]:
        """Summarize the collected market in numbers the user can scan."""
        view_counts = [video.get("view_count", 0) for video in videos]
        views_per_day = [video.get("views_per_day", 0) for video in videos]
        engagement_rates = [video.get("engagement_rate", 0) for video in videos]
        comment_rates = [video.get("comment_rate", 0) for video in videos]
        relevance_scores = [video.get("relevance", {}).get("score", 0) for video in videos]
        return {
            "total_videos": len(videos),
            "max_views": max(view_counts) if view_counts else 0,
            "median_views": self._median(view_counts),
            "max_views_per_day": max(views_per_day) if views_per_day else 0,
            "median_views_per_day": self._median(views_per_day),
            "avg_views_per_day": self._average(views_per_day),
            "avg_engagement_rate": round(self._average(engagement_rates), 5),
            "avg_comment_rate": round(self._average(comment_rates), 5),
            "videos_with_comments": len([video for video in videos if video.get("comments")]),
            "avg_relevance_score": round(self._average(relevance_scores), 2),
            "relevance_filter": relevance_filter,
            "format_stats": format_stats,
        }

    def _breakout_videos(self, videos: list[dict]) -> list[dict]:
        return sorted(videos, key=lambda item: item.get("breakout_score", 0), reverse=True)[:8]

    def _channel_outperformers(self, videos: list[dict]) -> list[dict]:
        return sorted(
            videos,
            key=lambda item: (item.get("views_per_subscriber", 0), item.get("views_per_day", 0)),
            reverse=True,
        )[:8]

    def _comment_targets(self, videos: list[dict]) -> list[str]:
        targets = []
        for video in self._breakout_videos(videos)[:5]:
            if video.get("comment_count", 0) > 0:
                targets.append(video["video_id"])
        for video in self._channel_outperformers(videos)[:3]:
            if video.get("comment_count", 0) > 0:
                targets.append(video["video_id"])
        return self._dedupe(targets)[:6]

    def _attach_comments(self, videos: list[dict], comments_by_video: dict[str, list[dict]]) -> None:
        for video in videos:
            video["comments"] = comments_by_video.get(video.get("video_id", ""), [])

    def _comment_samples(self, videos: list[dict]) -> list[dict]:
        samples = []
        for video in videos:
            # Top comments often include jokes or creator pins. Looking a bit
            # deeper gives real viewer problems a chance to surface.
            for comment in video.get("comments", [])[:10]:
                signal = self._comment_signal(comment, video)
                if signal["rejected"]:
                    continue
                samples.append(
                    {
                        "video_id": video.get("video_id", ""),
                        "video_title": video.get("title", ""),
                        "video_channel_title": video.get("channel_title", ""),
                        "video_channel_id": video.get("channel_id", ""),
                        "text": comment.get("text", ""),
                        "author": comment.get("author", ""),
                        "author_channel_id": comment.get("author_channel_id", ""),
                        "like_count": comment.get("like_count", 0),
                        "reply_count": comment.get("reply_count", 0),
                        "viewer_signal_score": signal["score"],
                        "comment_reasons": signal["reasons"],
                    }
                )
        return sorted(
            samples,
            key=lambda item: (item["viewer_signal_score"], item["like_count"], item["reply_count"]),
            reverse=True,
        )[:30]

    def _comment_signal(self, comment: dict, video: dict) -> dict:
        """Reject creator/promo comments and score useful viewer signals."""
        text = re.sub(r"\s+", " ", comment.get("text", "")).strip()
        lowered = text.lower()
        reasons = []
        score = 0

        if self._comment_is_creator(comment, video):
            return {
                "rejected": True,
                "score": 0,
                "reasons": ["creator or channel-owned comment"],
            }
        if self._comment_is_promotional(lowered):
            return {
                "rejected": True,
                "score": 0,
                "reasons": ["promotional or channel update comment"],
            }

        if "?" in text:
            score += 30
            reasons.append("viewer question")
        if any(marker in lowered for marker in ("stuck", "confused", "struggle", "worried", "afraid", "problem")):
            score += 25
            reasons.append("explicit frustration or concern")
        if any(marker in lowered for marker in ("healthcare", "insurance", "aca", "premium", "tax", "roth", "401k")):
            score += 20
            reasons.append("specific retirement planning issue")
        if any(marker in lowered for marker in ("i am", "i'm", "my ", "we ", "me and", "in my")):
            score += 10
            reasons.append("personal situation")

        likes = min(comment.get("like_count", 0), 500)
        replies = min(comment.get("reply_count", 0), 100)
        score += int(likes / 25) + int(replies / 5)

        return {
            "rejected": False,
            "score": min(score, 100),
            "reasons": reasons[:4],
        }

    def _comment_is_creator(self, comment: dict, video: dict) -> bool:
        """Detect comments from the same channel that published the video."""
        author_channel_id = comment.get("author_channel_id", "")
        video_channel_id = video.get("channel_id", "")
        if author_channel_id and video_channel_id and author_channel_id == video_channel_id:
            return True

        author = self._identity_text(comment.get("author", ""))
        channel = self._identity_text(video.get("channel_title", ""))
        return bool(author and channel and author == channel)

    def _comment_is_promotional(self, lowered: str) -> bool:
        """Catch pinned updates, subscribe asks, links, and creator promos."""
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
        )
        update_markers = ("update:", "hot off the press", "i just finished making")
        if any(marker in lowered for marker in update_markers):
            return True
        return sum(1 for marker in promo_markers if marker in lowered) >= 2

    def _identity_text(self, value: str) -> str:
        return re.sub(r"[^a-z0-9]+", "", value.lower().lstrip("@"))

    def _strategic_videos(self, videos: list[dict]) -> list[dict]:
        """Prefer strong-fit videos for strategy while keeping fallback coverage."""
        strong_fit = [
            video for video in videos
            if video.get("relevance", {}).get("score", 0) >= 65
        ]
        return strong_fit if len(strong_fit) >= 5 else videos

    def _script_worthy_videos(self, videos: list[dict]) -> list[dict]:
        """Prefer videos with enough duration to reveal structure for scripts."""
        scriptable = [
            video for video in videos
            if video.get("relevance", {}).get("score", 0) >= 60
            and video.get("format_bucket") in {"midform", "longform"}
        ]
        return sorted(scriptable, key=lambda item: item.get("breakout_score", 0), reverse=True)[:12]

    def _format_stats(self, videos: list[dict]) -> dict:
        """Summarize whether the topic is mostly Shorts, midform, or longform."""
        stats = {}
        for bucket in ("shortform", "midform", "longform", "unknown"):
            bucket_videos = [video for video in videos if video.get("format_bucket") == bucket]
            stats[bucket] = {
                "count": len(bucket_videos),
                "avg_views_per_day": self._average(video.get("views_per_day", 0) for video in bucket_videos),
                "avg_breakout_score": round(
                    self._average(video.get("breakout_score", 0) for video in bucket_videos),
                    2,
                ),
                "avg_relevance_score": round(
                    self._average(video.get("relevance", {}).get("score", 0) for video in bucket_videos),
                    2,
                ),
            }
        total = max(len(videos), 1)
        stats["dominant_format"] = max(
            ("shortform", "midform", "longform", "unknown"),
            key=lambda bucket: stats[bucket]["count"],
        )
        stats["script_worthy_count"] = len(
            [
                video for video in videos
                if video.get("relevance", {}).get("score", 0) >= 60
                and video.get("format_bucket") in {"midform", "longform"}
            ]
        )
        stats["shortform_share"] = round(stats["shortform"]["count"] / total, 3)
        return stats

    def _normalized_query_plan(self, topic: str, query_plan: list[dict] | None) -> list[dict]:
        if query_plan:
            return [item for item in query_plan if item.get("query")]
        return [{"query": topic, "purpose": "base topic search", "niche_lane": "auto"}]

    def _seed_video_ids(self, seed_videos: list[str]) -> list[str]:
        ids = []
        for value in seed_videos:
            value = value.strip()
            if not value:
                continue
            parsed = urllib.parse.urlparse(value)
            query_id = urllib.parse.parse_qs(parsed.query).get("v", [""])[0]
            if query_id:
                ids.append(query_id)
            elif re.fullmatch(r"[A-Za-z0-9_-]{8,}", value):
                ids.append(value)
        return self._dedupe(ids)

    def _cache_path(
        self,
        topic: str,
        max_results: int,
        query_plan: list[dict],
        manual_brief: dict,
        comments_per_video: int,
    ) -> Path | None:
        if not self.cache_dir:
            return None
        fingerprint_data = {
            "query_plan": query_plan,
            "include": manual_brief.get("include_keywords", []),
            "must_include": manual_brief.get("must_include_keywords", []),
            "exclude": manual_brief.get("exclude_keywords", []),
            "hard_exclude": manual_brief.get("hard_exclude_keywords", []),
            "seed_videos": manual_brief.get("seed_videos", []),
            "language": manual_brief.get("language", "auto"),
            "content_type": manual_brief.get("content_type", "both"),
            "target_age": manual_brief.get("target_age", "general"),
            "avoid_kids_content": manual_brief.get("avoid_kids_content", True),
            "comments_per_video": comments_per_video,
            "relevance_filter_version": self.RELEVANCE_FILTER_VERSION,
        }
        fingerprint = hashlib.sha1(
            json.dumps(fingerprint_data, sort_keys=True).encode("utf-8")
        ).hexdigest()[:10]
        return self.cache_dir / f"{slugify(topic)}_{max_results}_{fingerprint}.json"

    def _thumbnail_url(self, snippet: dict[str, Any]) -> str:
        thumbnails = snippet.get("thumbnails", {})
        for size in ("maxres", "high", "medium", "default"):
            if size in thumbnails:
                return thumbnails[size].get("url", "")
        return ""

    def _video_text(self, video: dict) -> str:
        parts = [
            video.get("title", ""),
            video.get("description", ""),
            video.get("channel_title", ""),
            " ".join(video.get("tags", [])),
        ]
        return " ".join(parts).lower()

    def _views_per_subscriber(self, video: dict) -> float:
        subscribers = video.get("subscriber_count", 0)
        views = video.get("view_count", 0)
        if subscribers <= 0:
            return float(views)
        return views / subscribers

    def _duration_seconds(self, iso_duration: str) -> int:
        """Parse YouTube's ISO-8601 duration strings like `PT8M12S`."""
        match = re.fullmatch(
            r"P(?:(?P<days>\d+)D)?T?(?:(?P<hours>\d+)H)?(?:(?P<minutes>\d+)M)?(?:(?P<seconds>\d+)S)?",
            iso_duration or "",
        )
        if not match:
            return 0
        days = self._to_int(match.group("days"))
        hours = self._to_int(match.group("hours"))
        minutes = self._to_int(match.group("minutes"))
        seconds = self._to_int(match.group("seconds"))
        return days * 86400 + hours * 3600 + minutes * 60 + seconds

    def _format_bucket(self, duration_seconds: int) -> str:
        """Classify videos by duration for research, not by official labels."""
        if duration_seconds <= 0:
            return "unknown"
        if duration_seconds <= self.SHORTFORM_MAX_SECONDS:
            return "shortform"
        if duration_seconds < self.LONGFORM_MIN_SECONDS:
            return "midform"
        return "longform"

    def _freshness_score(self, age_days: int) -> int:
        if age_days <= 30:
            return 10
        if age_days <= 90:
            return 8
        if age_days <= 365:
            return 5
        if age_days <= 1095:
            return 3
        return 1

    def _scale(self, value: float, max_value: float, points: int) -> int:
        if max_value <= 0:
            return 0
        return int((value / max_value) * points)

    def _to_int(self, value: Any) -> int:
        try:
            return int(value)
        except (TypeError, ValueError):
            return 0

    def _age_days(self, published_at: str) -> int:
        try:
            published = datetime.fromisoformat(published_at.replace("Z", "+00:00"))
        except ValueError:
            return 0
        delta = datetime.now(timezone.utc) - published
        return max(delta.days, 1)

    def _views_per_day(self, view_count: int, published_at: str) -> int:
        age = self._age_days(published_at)
        return int(view_count / max(age, 1))

    def _median(self, values: list[int]) -> int:
        if not values:
            return 0
        sorted_values = sorted(values)
        midpoint = len(sorted_values) // 2
        if len(sorted_values) % 2:
            return sorted_values[midpoint]
        return int((sorted_values[midpoint - 1] + sorted_values[midpoint]) / 2)

    def _average(self, values: Any) -> float:
        values = list(values)
        if not values:
            return 0
        return sum(values) / len(values)

    def _dedupe(self, values: Any) -> list[str]:
        seen = set()
        deduped = []
        for value in values:
            if not value or value in seen:
                continue
            seen.add(value)
            deduped.append(value)
        return deduped

    def _chunks(self, values: list[str], size: int) -> list[list[str]]:
        return [values[index:index + size] for index in range(0, len(values), size)]

    def _ssl_context(self):
        try:
            import certifi

            return ssl.create_default_context(cafile=certifi.where())
        except ImportError:
            return ssl.create_default_context()
