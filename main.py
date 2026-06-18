#!/usr/bin/env python3
"""Command line entry point for YouTube AI Factory v2."""

from __future__ import annotations

import argparse
import json
import shlex
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from youtube_factory.agents.idea_agent import IdeaAgent
from youtube_factory.agents.outline_agent import OutlineAgent
from youtube_factory.agents.research_agent import ResearchAgent
from youtube_factory.core.llm import LLMClient
from youtube_factory.core.paths import Workspace, load_settings, slugify, timestamp, write_json
from youtube_factory.sources.youtube_source import YouTubeDataSource
from youtube_factory.workflows.pipeline import YoutubeFactoryPipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="YouTube AI Factory v2 - local-first content pipeline",
    )
    subparsers = parser.add_subparsers(dest="command")

    run_parser = subparsers.add_parser("run", help="Run the full draft pipeline")
    run_parser.add_argument("--topic", required=True, help="Video topic or niche")
    run_parser.add_argument("--audience", default=None, help="Target audience")
    run_parser.add_argument("--style", default=None, help="Channel/video style")
    run_parser.add_argument("--tone", default="clear, energetic, realistic", help="Writing tone")
    run_parser.add_argument(
        "--research-source",
        default=None,
        choices=["offline", "youtube", "auto"],
        help="Research data source. Defaults to config setting.",
    )
    run_parser.add_argument(
        "--youtube-max-results",
        default=None,
        type=int,
        help="Max YouTube search results to collect when using YouTube research.",
    )
    run_parser.add_argument(
        "--youtube-comments-per-video",
        default=None,
        type=int,
        help="Top comments to sample per selected YouTube video.",
    )
    run_parser.add_argument(
        "--manual-brief",
        default=None,
        help="Path to a JSON manual research brief.",
    )
    run_parser.add_argument("--topic-context", default=None, help="Manual context for ambiguous topics")
    run_parser.add_argument(
        "--preferred-niche",
        default=None,
        choices=["auto", "pov_life_as", "education", "goal_instruction", "review", "random"],
        help="Manual niche lane preference for research.",
    )
    run_parser.add_argument(
        "--lock-preferred-niche",
        dest="lock_preferred_niche",
        action="store_true",
        default=None,
        help="Strongly downrank ideas outside the preferred niche.",
    )
    run_parser.add_argument(
        "--no-lock-preferred-niche",
        dest="lock_preferred_niche",
        action="store_false",
        help="Keep preferred niche as a soft bias.",
    )
    run_parser.add_argument(
        "--language",
        default=None,
        choices=["auto", "english"],
        help="Manual language filter for research results.",
    )
    run_parser.add_argument(
        "--content-type",
        default=None,
        choices=["both", "shortform", "midform", "longform", "scriptable"],
        help="Video format to analyze: both, shortform, midform, longform, or scriptable.",
    )
    run_parser.add_argument(
        "--target-age",
        default=None,
        choices=["general", "adult", "teens", "kids"],
        help="Audience age filter used by relevance checks.",
    )
    run_parser.add_argument(
        "--avoid-kids-content",
        dest="avoid_kids_content",
        action="store_true",
        default=None,
        help="Reject kid-focused videos unless the target age is kids.",
    )
    run_parser.add_argument(
        "--allow-kids-content",
        dest="avoid_kids_content",
        action="store_false",
        help="Allow kid-focused videos in research results.",
    )
    run_parser.add_argument(
        "--include-keyword",
        action="append",
        default=[],
        help="Keyword that YouTube results should include. Can be passed multiple times.",
    )
    run_parser.add_argument(
        "--exclude-keyword",
        action="append",
        default=[],
        help="Keyword that YouTube results should exclude. Can be passed multiple times.",
    )
    run_parser.add_argument(
        "--must-include-keyword",
        action="append",
        default=[],
        help="Explicit hard include keyword. Can be passed multiple times.",
    )
    run_parser.add_argument(
        "--hard-exclude-keyword",
        action="append",
        default=[],
        help="Explicit hard exclude keyword. Can be passed multiple times.",
    )
    run_parser.add_argument(
        "--seed-video",
        action="append",
        default=[],
        help="YouTube URL or video ID to include in research. Can be passed multiple times.",
    )
    run_parser.add_argument(
        "--favor",
        action="append",
        default=[],
        help="Manual preference to favor during research. Can be passed multiple times.",
    )
    run_parser.add_argument(
        "--avoid",
        action="append",
        default=[],
        help="Manual preference to avoid during research. Can be passed multiple times.",
    )
    run_parser.add_argument(
        "--provider",
        default=None,
        choices=["template", "ollama"],
        help="LLM provider. Defaults to config setting.",
    )
    run_parser.add_argument("--model", default=None, help="Model name for the selected provider")
    run_parser.add_argument(
        "--llm-timeout",
        default=None,
        type=int,
        help="Seconds to wait for LLM generation before falling back to templates.",
    )

    research_parser = subparsers.add_parser("research", help="Run only the ResearchAgent")
    research_parser.add_argument("--topic", required=True, help="Video topic or niche")
    research_parser.add_argument("--audience", default=None, help="Target audience")
    research_parser.add_argument("--style", default=None, help="Channel/video style")
    research_parser.add_argument(
        "--research-source",
        default=None,
        choices=["offline", "youtube", "auto"],
        help="Research data source. Defaults to config setting.",
    )
    research_parser.add_argument(
        "--youtube-max-results",
        default=None,
        type=int,
        help="Max YouTube search results to collect when using YouTube research.",
    )
    research_parser.add_argument(
        "--youtube-comments-per-video",
        default=None,
        type=int,
        help="Top comments to sample per selected YouTube video.",
    )
    research_parser.add_argument(
        "--manual-brief",
        default=None,
        help="Path to a JSON manual research brief.",
    )
    research_parser.add_argument("--topic-context", default=None, help="Manual context for ambiguous topics")
    research_parser.add_argument(
        "--preferred-niche",
        default=None,
        choices=["auto", "pov_life_as", "education", "goal_instruction", "review", "random"],
        help="Manual niche lane preference for research.",
    )
    research_parser.add_argument(
        "--lock-preferred-niche",
        dest="lock_preferred_niche",
        action="store_true",
        default=None,
        help="Strongly downrank ideas outside the preferred niche.",
    )
    research_parser.add_argument(
        "--no-lock-preferred-niche",
        dest="lock_preferred_niche",
        action="store_false",
        help="Keep preferred niche as a soft bias.",
    )
    research_parser.add_argument(
        "--language",
        default=None,
        choices=["auto", "english"],
        help="Manual language filter for research results.",
    )
    research_parser.add_argument(
        "--content-type",
        default=None,
        choices=["both", "shortform", "midform", "longform", "scriptable"],
        help="Video format to analyze: both, shortform, midform, longform, or scriptable.",
    )
    research_parser.add_argument(
        "--target-age",
        default=None,
        choices=["general", "adult", "teens", "kids"],
        help="Audience age filter used by relevance checks.",
    )
    research_parser.add_argument(
        "--avoid-kids-content",
        dest="avoid_kids_content",
        action="store_true",
        default=None,
        help="Reject kid-focused videos unless the target age is kids.",
    )
    research_parser.add_argument(
        "--allow-kids-content",
        dest="avoid_kids_content",
        action="store_false",
        help="Allow kid-focused videos in research results.",
    )
    research_parser.add_argument(
        "--include-keyword",
        action="append",
        default=[],
        help="Keyword that YouTube results should include. Can be passed multiple times.",
    )
    research_parser.add_argument(
        "--exclude-keyword",
        action="append",
        default=[],
        help="Keyword that YouTube results should exclude. Can be passed multiple times.",
    )
    research_parser.add_argument(
        "--must-include-keyword",
        action="append",
        default=[],
        help="Explicit hard include keyword. Can be passed multiple times.",
    )
    research_parser.add_argument(
        "--hard-exclude-keyword",
        action="append",
        default=[],
        help="Explicit hard exclude keyword. Can be passed multiple times.",
    )
    research_parser.add_argument(
        "--seed-video",
        action="append",
        default=[],
        help="YouTube URL or video ID to include in research. Can be passed multiple times.",
    )
    research_parser.add_argument(
        "--favor",
        action="append",
        default=[],
        help="Manual preference to favor during research. Can be passed multiple times.",
    )
    research_parser.add_argument(
        "--avoid",
        action="append",
        default=[],
        help="Manual preference to avoid during research. Can be passed multiple times.",
    )
    research_parser.add_argument(
        "--output",
        default=None,
        help="Where to save research.json. Defaults to workspace/agent_runs/<timestamp>_<topic>/research.json.",
    )

    ideas_parser = subparsers.add_parser("ideas", help="Run only the IdeaAgent from a research.json file")
    ideas_parser.add_argument(
        "--research",
        required=True,
        help="Path to a research.json file. You can edit this file before running ideas.",
    )
    ideas_parser.add_argument(
        "--count",
        default=None,
        type=int,
        help="Number of final ideas to return. Defaults to config pipeline.ideas_per_run.",
    )
    ideas_parser.add_argument(
        "--output",
        default=None,
        help="Where to save ideas.json. Defaults to the same folder as the research file.",
    )

    outline_parser = subparsers.add_parser("outline", help="Run only the OutlineAgent from research.json and ideas.json")
    outline_parser.add_argument(
        "--research",
        required=True,
        help="Path to the research.json file used to create the ideas.",
    )
    outline_parser.add_argument(
        "--ideas",
        required=True,
        help="Path to an ideas.json file. You can edit this file before running outline.",
    )
    outline_parser.add_argument(
        "--idea-rank",
        default=1,
        type=int,
        help="Which ranked idea to outline. Defaults to 1.",
    )
    outline_parser.add_argument(
        "--target-duration",
        default=None,
        type=int,
        help="Target video duration in minutes. Defaults to config pipeline.target_duration_minutes.",
    )
    outline_parser.add_argument(
        "--output",
        default=None,
        help="Where to save outline.json. Defaults to the same folder as the ideas file.",
    )
    outline_parser.add_argument(
        "--blueprint-output",
        default=None,
        help="Where to save script_blueprint.json. Defaults to the same folder as the ideas file.",
    )

    status_parser = subparsers.add_parser("llm-status", help="Check LLM provider readiness")
    status_parser.add_argument(
        "--provider",
        default=None,
        choices=["template", "ollama", "openai"],
        help="Provider to check. Defaults to config setting.",
    )
    status_parser.add_argument("--model", default=None, help="Model name to check")

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "llm-status":
        client = LLMClient(load_settings(), provider=args.provider, model=args.model)
        status = client.status()
        print("\nLLM status")
        for key, value in status.items():
            print(f"{key}: {value}")
        print()
        return 0 if status.get("ready") else 1

    if args.command == "research":
        return run_research_command(args)

    if args.command == "ideas":
        return run_ideas_command(args)

    if args.command == "outline":
        return run_outline_command(args)

    if args.command != "run":
        parser.print_help()
        return 1

    pipeline = YoutubeFactoryPipeline(
        provider=args.provider,
        model=args.model,
        llm_timeout=args.llm_timeout,
    )
    result = pipeline.run(
        topic=args.topic,
        audience=args.audience,
        style=args.style,
        tone=args.tone,
        research_source=args.research_source,
        youtube_max_results=args.youtube_max_results,
        youtube_comments_per_video=args.youtube_comments_per_video,
        manual_brief=manual_research_brief(args),
    )

    manifest = result["manifest"]
    critique = result["critique"]
    selected = result["ideas"]["selected_idea"]
    source = result["script"].get("draft_source", {})

    print("\nYouTube AI Factory v2 draft ready")
    print(f"Title: {selected['title']}")
    print(f"Score: {critique['score']}/{critique['max_score']}")
    source_mode = "LLM" if source.get("used_llm") else "deterministic"
    print(f"Script source: {source.get('provider')} ({source_mode})")
    if source.get("fallback_reason"):
        print(f"Fallback reason: {source['fallback_reason']}")
    print(f"Research sources: {', '.join(result['research'].get('sources_used', []))}")
    for error in result["research"].get("source_errors", []):
        print(f"Research warning: {error['source']} - {error['error']}")
    print(f"Project: {manifest['project_dir']}")
    print("\nNext steps:")
    for step in manifest["next_steps"]:
        print(f"- {step}")
    print()
    return 0


def run_research_command(args: argparse.Namespace) -> int:
    """Run only ResearchAgent and save the result for manual review/editing."""
    settings = load_settings()
    pipeline_settings = settings.get("pipeline", {})
    workspace = Workspace(settings)
    workspace.ensure()

    audience = args.audience or pipeline_settings.get("default_audience", "beginners")
    style = args.style or pipeline_settings.get("default_style", "faceless educational")
    source = args.research_source or pipeline_settings.get("research_source", "auto")
    max_results = args.youtube_max_results or pipeline_settings.get("youtube_max_results", 12)
    comments_per_video = args.youtube_comments_per_video or pipeline_settings.get("youtube_comments_per_video", 4)
    manual_brief = {
        **pipeline_settings.get("manual_research_brief", {}),
        **manual_research_brief(args),
    }

    youtube_source = YouTubeDataSource(
        cache_dir=workspace.root / "cache" / "youtube",
        timeout_seconds=20,
    )
    research_agent = ResearchAgent(youtube_source=youtube_source)
    research = research_agent.run(
        topic=args.topic,
        audience=audience,
        style=style,
        source=source,
        max_results=max_results,
        manual_brief=manual_brief,
        comments_per_video=comments_per_video,
    )

    output_path = Path(args.output) if args.output else standalone_artifact_path(workspace, args.topic, "research.json")
    write_json(output_path, research)

    print("\nResearchAgent complete")
    print(f"Topic: {research['topic']}")
    print(f"Research sources: {', '.join(research.get('sources_used', []))}")
    print(f"Evidence: {research.get('youtube_market_stats', {}).get('evidence_status', 'unknown')}")
    top_lane = research.get("recommended_niche_lanes", [{}])[0].get("niche_lane", "none")
    print(f"Top niche lane: {top_lane}")
    for error in research.get("source_errors", []):
        print(f"Research warning: {error['source']} - {error['error']}")
    print(f"Saved: {output_path}")
    print("\nReview or edit this file, then run:")
    print(f"python3 main.py ideas --research {shell_path(output_path)}")
    print()
    return 0


def run_ideas_command(args: argparse.Namespace) -> int:
    """Run only IdeaAgent using a research artifact chosen by the user."""
    settings = load_settings()
    pipeline_settings = settings.get("pipeline", {})
    research_path = Path(args.research)
    with research_path.open("r", encoding="utf-8") as file:
        research = json.load(file)

    count = args.count or pipeline_settings.get("ideas_per_run", 5)
    ideas = IdeaAgent().run(research=research, count=count)
    output_path = Path(args.output) if args.output else research_path.parent / "ideas.json"
    write_json(output_path, ideas)

    selected = ideas["selected_idea"]
    print("\nIdeaAgent complete")
    print(f"Topic: {ideas['topic']}")
    print(f"Selected title: {selected['title']}")
    print(f"Selected score: {selected['score']}/100")
    print(f"Evidence strength: {selected.get('evidence_strength', '')}")
    print(f"Why selected: {short_terminal(selected.get('why_this_won') or ideas.get('why_selected_idea', ''))}")
    print("\nRanked ideas:")
    for idea in ideas.get("ideas", []):
        print(f"{idea.get('rank')}. {idea.get('score')}/100 - {idea.get('title')}")
    print(f"Saved: {output_path}")
    print("\nReview or edit this file, then run:")
    print(
        "python3 main.py outline "
        f"--research {shell_path(research_path)} "
        f"--ideas {shell_path(output_path)} "
        "--idea-rank 1"
    )
    print("\nTo outline a different idea, change --idea-rank to 2, 3, 4, or 5.")
    print()
    return 0


def run_outline_command(args: argparse.Namespace) -> int:
    """Run only OutlineAgent using reviewed research and idea artifacts."""
    settings = load_settings()
    pipeline_settings = settings.get("pipeline", {})
    research_path = Path(args.research)
    ideas_path = Path(args.ideas)
    with research_path.open("r", encoding="utf-8") as file:
        research = json.load(file)
    with ideas_path.open("r", encoding="utf-8") as file:
        ideas = json.load(file)

    idea = select_idea_by_rank(ideas, args.idea_rank)
    target_duration = args.target_duration or pipeline_settings.get("target_duration_minutes", 8)
    outline = OutlineAgent().run(
        research=research,
        idea=idea,
        target_duration_minutes=target_duration,
    )

    output_path = Path(args.output) if args.output else ideas_path.parent / "outline.json"
    blueprint_path = (
        Path(args.blueprint_output)
        if args.blueprint_output
        else ideas_path.parent / "script_blueprint.json"
    )
    write_json(output_path, outline)
    write_json(blueprint_path, outline.get("script_blueprint", {}))

    print("\nOutlineAgent complete")
    print(f"Topic: {outline['topic']}")
    print(f"Outlined idea rank: {args.idea_rank}")
    print(f"Title: {outline['title']}")
    print(f"Target duration: {outline['target_duration_minutes']} minutes")
    print(f"Sections: {len(outline.get('sections', []))}")
    print(f"Saved outline: {output_path}")
    print(f"Saved blueprint: {blueprint_path}")
    print("\nReview or edit these files before moving to ScriptAgent.")
    print("Next command will be added when we wire the standalone script step.")
    print()
    return 0


def select_idea_by_rank(ideas: dict, rank: int) -> dict:
    """Find an idea by displayed rank, with a friendly error if it is missing."""
    for idea in ideas.get("ideas", []):
        if idea.get("rank") == rank:
            return idea
    available = [idea.get("rank") for idea in ideas.get("ideas", [])]
    raise SystemExit(f"Idea rank {rank} was not found. Available ranks: {available}")


def shell_path(path: Path) -> str:
    """Quote paths so the printed next command can be copied into a shell."""
    return shlex.quote(str(path))


def short_terminal(text: str, limit: int = 180) -> str:
    """Keep terminal summaries readable while preserving the main point."""
    text = " ".join((text or "").split())
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."


def standalone_artifact_path(workspace: Workspace, topic: str, filename: str) -> Path:
    """Create a standalone agent output path outside full project packages."""
    folder = workspace.root / "agent_runs" / f"{timestamp()}_{slugify(topic)}"
    return folder / filename


def manual_research_brief(args: argparse.Namespace) -> dict:
    """Merge optional JSON and CLI flags into one manual steering brief."""
    brief = {}
    if args.manual_brief:
        path = Path(args.manual_brief)
        with path.open("r", encoding="utf-8") as file:
            brief.update(json.load(file))

    # CLI flags override the JSON file because they are the most explicit input
    # for this run.
    if args.topic_context is not None:
        brief["topic_context"] = args.topic_context
    if args.preferred_niche is not None:
        brief["preferred_niche"] = args.preferred_niche
    if getattr(args, "lock_preferred_niche", None) is not None:
        brief["lock_preferred_niche"] = args.lock_preferred_niche
    if getattr(args, "language", None) is not None:
        brief["language"] = args.language
    if getattr(args, "content_type", None) is not None:
        brief["content_type"] = args.content_type
    if getattr(args, "target_age", None) is not None:
        brief["target_age"] = args.target_age
    if getattr(args, "avoid_kids_content", None) is not None:
        brief["avoid_kids_content"] = args.avoid_kids_content
    if args.include_keyword:
        brief["include_keywords"] = args.include_keyword
    if args.exclude_keyword:
        brief["exclude_keywords"] = args.exclude_keyword
    if getattr(args, "must_include_keyword", None):
        brief["must_include_keywords"] = args.must_include_keyword
    if getattr(args, "hard_exclude_keyword", None):
        brief["hard_exclude_keywords"] = args.hard_exclude_keyword
    if args.seed_video:
        brief["seed_videos"] = args.seed_video
    if args.favor:
        brief["favor"] = args.favor
    if args.avoid:
        brief["avoid"] = args.avoid
    return brief


if __name__ == "__main__":
    raise SystemExit(main())
