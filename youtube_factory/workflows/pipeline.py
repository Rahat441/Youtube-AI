"""Main v2 pipeline orchestration."""

from __future__ import annotations

from youtube_factory.agents.critique_agent import CritiqueAgent
from youtube_factory.agents.idea_agent import IdeaAgent
from youtube_factory.agents.outline_agent import OutlineAgent
from youtube_factory.agents.package_agent import PackageAgent
from youtube_factory.agents.research_agent import ResearchAgent
from youtube_factory.agents.script_agent import ScriptAgent
from youtube_factory.core.llm import LLMClient
from youtube_factory.core.paths import Workspace, load_settings


class YoutubeFactoryPipeline:
    """Run the v2 content pipeline."""

    def __init__(
        self,
        provider: str | None = None,
        model: str | None = None,
        llm_timeout: int | None = None,
    ):
        self.settings = load_settings()
        self.workspace = Workspace(self.settings)
        self.llm = LLMClient(
            self.settings,
            provider=provider,
            model=model,
            timeout_seconds=llm_timeout,
        )
        self.research_agent = ResearchAgent()
        self.idea_agent = IdeaAgent()
        self.outline_agent = OutlineAgent()
        self.script_agent = ScriptAgent(self.llm)
        self.critique_agent = CritiqueAgent()
        self.package_agent = PackageAgent(self.workspace)

    def run(
        self,
        topic: str,
        audience: str | None = None,
        style: str | None = None,
        tone: str = "clear, energetic, realistic",
    ) -> dict:
        """Run research through packaging."""
        pipeline_settings = self.settings.get("pipeline", {})
        audience = audience or pipeline_settings.get("default_audience", "beginners")
        style = style or pipeline_settings.get("default_style", "faceless educational")
        target_duration = pipeline_settings.get("target_duration_minutes", 8)
        idea_count = pipeline_settings.get("ideas_per_run", 5)

        research = self.research_agent.run(topic=topic, audience=audience, style=style)
        ideas = self.idea_agent.run(research=research, count=idea_count)
        outline = self.outline_agent.run(
            research=research,
            idea=ideas["selected_idea"],
            target_duration_minutes=target_duration,
        )
        script = self.script_agent.run(outline=outline, tone=tone)
        critique = self.critique_agent.run(script=script, outline=outline)
        manifest = self.package_agent.run(
            research=research,
            ideas=ideas,
            outline=outline,
            script=script,
            critique=critique,
        )

        return {
            "research": research,
            "ideas": ideas,
            "outline": outline,
            "script": script,
            "critique": critique,
            "manifest": manifest,
        }
