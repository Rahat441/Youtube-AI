"""Package generated artifacts into an editing-ready folder."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from youtube_factory.core.markdown import bullet_list
from youtube_factory.core.paths import Workspace, write_json, write_text


class PackageAgent:
    """Save a complete local project package."""

    def __init__(self, workspace: Workspace):
        self.workspace = workspace

    def run(
        self,
        research: dict,
        ideas: dict,
        outline: dict,
        script: dict,
        critique: dict,
    ) -> dict:
        project_dir = self.workspace.new_project_dir(script["topic"])
        artifacts_dir = project_dir / "artifacts"
        docs_dir = project_dir / "docs"

        write_json(artifacts_dir / "research.json", research)
        write_json(artifacts_dir / "ideas.json", ideas)
        write_json(artifacts_dir / "outline.json", outline)
        write_json(artifacts_dir / "script_blueprint.json", outline.get("script_blueprint", {}))
        write_json(artifacts_dir / "script.json", script)
        write_json(artifacts_dir / "critique.json", critique)

        write_text(docs_dir / "script.md", self._script_markdown(script))
        write_text(docs_dir / "critique.md", self._critique_markdown(critique))
        write_text(docs_dir / "editing_brief.md", self._editing_brief(outline, script, critique))

        manifest = {
            "agent": "PackageAgent",
            "created_at": datetime.now().isoformat(),
            "project_dir": str(project_dir),
            "title": script["title"],
            "topic": script["topic"],
            "score": critique["score"],
            "status": "draft_ready_for_review",
            "files": {
                "research": "artifacts/research.json",
                "ideas": "artifacts/ideas.json",
                "outline": "artifacts/outline.json",
                "script_blueprint": "artifacts/script_blueprint.json",
                "script_json": "artifacts/script.json",
                "critique_json": "artifacts/critique.json",
                "script": "docs/script.md",
                "critique": "docs/critique.md",
                "editing_brief": "docs/editing_brief.md",
            },
            "next_steps": [
                "Review critique.md and decide what to rewrite.",
                "Fact-check claims listed in research.json before publishing.",
                "Use editing_brief.md to gather visuals and build the video.",
            ],
        }
        write_json(project_dir / "project_manifest.json", manifest)
        return manifest

    def _script_markdown(self, script: dict) -> str:
        segment_blocks = []
        for segment in script.get("segments", []):
            segment_blocks.append(
                f"## {segment['name']}\n\n"
                f"Purpose: {segment['purpose']}\n\n"
                f"Target words: {segment.get('target_words', '')}\n\n"
                f"Actual words: {segment.get('word_count', '')}\n\n"
                f"On-screen text: {segment.get('on_screen_text', '')}\n\n"
                f"Visual keywords: {', '.join(segment.get('visual_keywords', []))}\n\n"
                f"{segment['voiceover']}\n"
            )
        script_body = "\n".join(segment_blocks) if segment_blocks else script["content"]
        return (
            f"# {script['title']}\n\n"
            f"Topic: {script['topic']}\n\n"
            f"Audience: {script['audience']}\n\n"
            f"Word count: {script['word_count']}\n\n"
            f"Target word count: {script.get('target_word_count', '')}\n\n"
            f"Estimated duration: {script['estimated_duration_seconds']} seconds\n\n"
            "## Blueprint Summary\n\n"
            f"Central question: {script.get('script_blueprint_summary', {}).get('central_question', '')}\n\n"
            f"Thesis: {script.get('script_blueprint_summary', {}).get('thesis', '')}\n\n"
            "## Script\n\n"
            f"{script_body}\n"
        )

    def _critique_markdown(self, critique: dict) -> str:
        category_lines = [
            f"- {name}: {entry['score']} - {entry['reason']}"
            for name, entry in critique["category_scores"].items()
        ]
        issue_lines = [
            f"- {issue['severity'].upper()}: {issue['type']} - {issue['finding']} Fix: {issue['fix']}"
            for issue in critique["issues"]
        ]
        return (
            f"# Critique\n\n"
            f"Score: {critique['score']}/{critique['max_score']}\n\n"
            "## Category Scores\n\n"
            f"{chr(10).join(category_lines)}\n\n"
            "## Issues\n\n"
            f"{chr(10).join(issue_lines) if issue_lines else 'No major issues found.'}\n\n"
            "## Rewrite Brief\n\n"
            f"{bullet_list(critique['rewrite_brief']) if critique['rewrite_brief'] else 'No rewrite required.'}\n"
        )

    def _editing_brief(self, outline: dict, script: dict, critique: dict) -> str:
        section_lines = []
        for section in outline["sections"]:
            section_lines.append(
                f"## {section['name']}\n\n"
                f"Purpose: {section['purpose']}\n\n"
                f"Beats:\n{bullet_list(section['beats'])}\n\n"
                f"B-roll:\n{bullet_list(section['b_roll'])}\n"
            )

        script_segment_lines = []
        for segment in script.get("segments", []):
            script_segment_lines.append(
                f"## {segment['name']}\n\n"
                f"On-screen text: {segment.get('on_screen_text', '')}\n\n"
                f"Visual keywords:\n{bullet_list(segment.get('visual_keywords', []))}\n\n"
                f"B-roll:\n{bullet_list(segment.get('b_roll', []))}\n"
            )

        return (
            f"# Editing Brief\n\n"
            f"Title: {script['title']}\n\n"
            f"Critique score: {critique['score']}/100\n\n"
            "## Script-First Rule\n\n"
            "The voiceover carries the video. Background clips should support pacing and emotion without adding new claims.\n\n"
            "## Retention Strategy\n\n"
            f"{bullet_list(outline['retention_strategy'])}\n\n"
            "## Script Segment Visual Plan\n\n"
            f"{chr(10).join(script_segment_lines)}\n\n"
            "## Outline Beats\n\n"
            f"{chr(10).join(section_lines)}"
        )
