#!/usr/bin/env python3
"""Command line entry point for YouTube AI Factory v2."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from youtube_factory.core.llm import LLMClient
from youtube_factory.core.paths import load_settings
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
    print(f"Project: {manifest['project_dir']}")
    print("\nNext steps:")
    for step in manifest["next_steps"]:
        print(f"- {step}")
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
