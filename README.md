# YouTube AI Factory v2

YouTube AI Factory v2 is a local-first content pipeline for turning a raw topic into a faceless YouTube video package. It researches YouTube demand, chooses a video idea, builds an outline, writes a draft script, critiques it, and saves everything into a project folder.

The project is designed around structured artifacts. Each agent produces JSON that the next agent can use, so you can inspect or improve any stage without guessing what happened.

## Quick Start

```bash
cd Youtube-Ai_v2
python3 main.py run --topic "make money with YouTube" --audience "beginners"
```

Generated projects are saved in:

```text
workspace/projects/
```

The default research mode is `auto`, which tries YouTube research first. If YouTube is unavailable, the pipeline still runs, but `research.json` clearly marks the evidence as incomplete.

## Pipeline Overview

```text
topic + settings
  -> ResearchAgent
  -> IdeaAgent
  -> OutlineAgent
  -> ScriptAgent
  -> CritiqueAgent
  -> PackageAgent
  -> workspace/projects/YYYYMMDD_HHMMSS_topic/
```

## Agent Roles

| Agent | Input | Responsibility | Output |
| --- | --- | --- | --- |
| `ResearchAgent` | Topic, audience, style, research mode, manual brief | Investigates YouTube market demand, title patterns, topic clusters, comments, content gaps, niche lanes, and fact-check risks. | `research.json` |
| `IdeaAgent` | `research` dict | Generates candidate ideas and scores them using YouTube demand, audience fit, gap, packaging, feasibility, and freshness. | `ideas.json` |
| `OutlineAgent` | `research` + selected idea | Builds the video structure, retention beats, b-roll prompts, and script blueprint. | `outline.json`, `script_blueprint.json` |
| `ScriptAgent` | `outline` + tone | Writes a first-draft voiceover script using the template writer or Ollama. | `script.json`, `docs/script.md` |
| `CritiqueAgent` | `script` + `outline` | Scores the script against a 100-point rubric and gives rewrite guidance. | `critique.json`, `docs/critique.md` |
| `PackageAgent` | All previous artifacts | Saves the final project folder with JSON artifacts and readable docs. | `project_manifest.json`, markdown docs |

## ResearchAgent

The ResearchAgent is the first and most important strategy stage. It is YouTube-first: when a `YOUTUBE_API_KEY` is available, it searches YouTube, collects video/channel/comment data, and turns that data into a market brief.

It answers questions like:

- Which title formats are common?
- Which angles are overused?
- Which videos are outperforming their channels?
- Which comments reveal viewer pain or confusion?
- Which topics need fact-checking?
- Which idea lane has demand but weak coverage?
- Which niche lane should this topic use?

Research output includes:

- `manual_brief`: your manual steering choices.
- `query_plan`: YouTube searches generated from the topic and niche lanes.
- `youtube_market_stats`: raw market summary.
- `topic_clusters`: detected clusters by niche lane.
- `title_patterns`: repeated title formats and performance stats.
- `overused_angles`: formats that are common enough to require differentiation.
- `breakout_videos`: videos with strong performance.
- `channel_outperformers`: videos doing unusually well for their channel size.
- `viewer_pains`: pain/questions mined from comments.
- `content_gaps`: demand pockets or weak coverage opportunities.
- `recommended_niche_lanes`: scored lane recommendations.
- `best_research_opportunity`: the main opportunity passed to the idea agent.
- `fact_check_topics`: claims or areas to verify before scripting.

## Niche Lanes

The research agent scores these content lanes:

| Niche | Use When |
| --- | --- |
| `pov_life_as` | You want story, simulation, identity, or "life as..." content. |
| `education` | You want to explain a topic clearly. |
| `goal_instruction` | You want to teach viewers how to achieve a goal. |
| `review` | You want to compare, rank, or review a product/service/tool/choice. |
| `random` | You want curiosity, weird facts, surprising history, or entertainment. |
| `auto` | You want YouTube evidence to recommend the lane. |

## Manual Research Brief

Manual steering helps with vague topics. For example, `Apples` could mean fruit, Apple Inc., recipes, farming, nutrition, or history. Use manual inputs to guide research.

Example manual brief:

```json
{
  "topic_context": "fruit, health, farming, food history",
  "preferred_niche": "auto",
  "lock_preferred_niche": false,
  "language": "english",
  "content_type": "scriptable",
  "target_age": "general",
  "avoid_kids_content": true,
  "include_keywords": ["apple fruit", "nutrition", "apple tree"],
  "must_include_keywords": [],
  "exclude_keywords": ["iphone", "macbook", "apple watch"],
  "hard_exclude_keywords": [],
  "seed_videos": [],
  "seed_channels": [],
  "favor": ["beginner friendly", "high comment rate"],
  "avoid": ["generic facts", "low effort listicles"],
  "fact_check_strictness": "high"
}
```

Run with a brief file:

```bash
python3 main.py run \
  --topic "Apples" \
  --manual-brief path/to/manual_research_brief.json
```

CLI flags override the JSON brief for that run.

Useful manual brief options:

| Field | Options | Effect |
| --- | --- | --- |
| `preferred_niche` | `auto`, `pov_life_as`, `education`, `goal_instruction`, `review`, `random` | Biases the idea direction toward a lane. |
| `lock_preferred_niche` | `true`, `false` | Strongly downranks ideas outside `preferred_niche`; use only when you are sure. |
| `language` | `auto`, `english` | Rejects mostly non-English titles when set to `english`. |
| `content_type` | `both`, `shortform`, `midform`, `longform`, `scriptable` | Controls whether research accepts short videos, longer videos, or script-friendly mid/long videos. |
| `target_age` | `general`, `adult`, `teens`, `kids` | Helps relevance filters decide whether kid-focused videos are useful or noisy. |
| `avoid_kids_content` | `true`, `false` | Rejects kid-focused results unless you explicitly want them. |
| `include_keywords` | list | Hard include keywords for the current run. |
| `must_include_keywords` | list | Clearer alias for hard include keywords. |
| `exclude_keywords` | list | Hard exclude keywords for the current run. |
| `hard_exclude_keywords` | list | Clearer alias for hard exclude keywords. |

## IdeaAgent

The IdeaAgent generates up to 12 internal candidates and returns the top ideas, usually 5 unless `ideas_per_run` changes in config.

The selected idea is chosen using this scoring model:

| Score Area | Points | What It Rewards |
| --- | ---: | --- |
| YouTube demand | 35 | Breakout videos, title patterns, views per day, channel outperformance. |
| Audience fit | 20 | Audience pain, beginner fit, topic intent, manual niche preference. |
| Differentiation/gap | 15 | Clear content gap, weak coverage, non-generic angle. |
| Packaging strength | 15 | Clickable title structure, numbers, contrast, clear promise. |
| Feasibility | 10 | Whether the idea can become a strong script. |
| Freshness/evidence | 5 | Whether evidence is live YouTube data or only fallback logic. |

Important: without YouTube data, demand and freshness scores are intentionally capped lower. That keeps fallback ideas from looking validated.

## Outline And Script Flow

The OutlineAgent creates two important artifacts:

- `outline.json`: video sections, retention strategy, beats, b-roll.
- `script_blueprint.json`: the writer-facing bridge from selected idea to script.

The ScriptAgent uses the blueprint to write:

- A flat `content` field for compatibility.
- Structured `segments` for editing.
- Segment-level voiceover, b-roll, visual keywords, on-screen text, word counts.

The current script writers are:

- `template`: deterministic, offline, reliable for testing.
- `ollama`: local LLM drafting, with template fallback if Ollama fails.

## Commands

### Manual Agent Workflow

Use this when you want to inspect or edit outputs between agents.

Step 1: run research only.

```bash
python3 main.py research \
  --topic "30 day AI tools plan" \
  --audience "busy agents" \
  --preferred-niche goal_instruction
```

This saves:

```text
workspace/agent_runs/YYYYMMDD_HHMMSS_topic/research.json
```

Step 2: open `research.json`, review it, and manually edit anything you want to steer.

Step 3: run ideas from that research file.

```bash
python3 main.py ideas \
  --research workspace/agent_runs/YYYYMMDD_HHMMSS_topic/research.json
```

This saves:

```text
workspace/agent_runs/YYYYMMDD_HHMMSS_topic/ideas.json
```

### Run The Full Pipeline

```bash
python3 main.py run --topic "make money with YouTube"
```

### Check Provider Status

```bash
python3 main.py llm-status --provider template
python3 main.py llm-status --provider ollama --model llama3.1
python3 main.py llm-status --provider openai
```

OpenAI generation is not implemented yet; `llm-status --provider openai` only checks whether the configured API key environment variable exists.

## Run Arguments

These arguments work with the full pipeline:

```bash
python3 main.py run
```

| Argument | Default | Options | Notes |
| --- | --- | --- | --- |
| `--topic` | Required | Any text | Main topic or niche for the project. |
| `--audience` | `beginners` | Any text | Target viewer group. |
| `--style` | `faceless educational` | Any text | Channel/video style stored in research. |
| `--tone` | `clear, energetic, realistic` | Any text | Script tone. Most useful with Ollama. |
| `--research-source` | `auto` | `auto`, `youtube`, `offline` | `auto` tries YouTube first. `offline` skips YouTube and creates an incomplete-evidence scaffold. |
| `--youtube-max-results` | `12` | Integer | Max results per YouTube search probe. YouTube clamps each search call to 1-25. |
| `--youtube-comments-per-video` | `4` | Integer | Number of top comments to sample for selected videos. More comments can use more quota. |
| `--manual-brief` | None | JSON path | Loads manual research steering from a file. |
| `--topic-context` | Empty | Any text | Adds context for ambiguous topics. |
| `--preferred-niche` | `auto` | `auto`, `pov_life_as`, `education`, `goal_instruction`, `review`, `random` | Biases or selects a niche lane. |
| `--lock-preferred-niche` | Config | Flag | Strongly downranks ideas outside the preferred niche. |
| `--no-lock-preferred-niche` | Config | Flag | Keeps preferred niche as a soft bias. |
| `--language` | `auto` | `auto`, `english` | Rejects mostly non-English title results when set to `english`. |
| `--content-type` | `both` | `both`, `shortform`, `midform`, `longform`, `scriptable` | Chooses the video duration type to analyze. `scriptable` favors mid/long videos. |
| `--target-age` | `general` | `general`, `adult`, `teens`, `kids` | Helps the relevance filter decide if kid-focused videos are noise. |
| `--avoid-kids-content` | Config | Flag | Rejects kid-focused videos unless target age is kids. |
| `--allow-kids-content` | Config | Flag | Allows kid-focused videos. |
| `--include-keyword` | Empty | Repeatable text | Keeps YouTube results containing these keywords. |
| `--exclude-keyword` | Empty | Repeatable text | Filters out unwanted meanings. |
| `--must-include-keyword` | Empty | Repeatable text | Explicit hard include keyword. |
| `--hard-exclude-keyword` | Empty | Repeatable text | Explicit hard exclude keyword. |
| `--seed-video` | Empty | Repeatable URL or ID | Adds specific videos to the research set. |
| `--favor` | Empty | Repeatable text | Records manual preferences to favor. |
| `--avoid` | Empty | Repeatable text | Records manual preferences to avoid. |
| `--provider` | `template` | `template`, `ollama` | Script drafting provider. |
| `--model` | Provider default | Any model name | Model for the selected provider. |
| `--llm-timeout` | Provider timeout | Integer seconds | Time to wait before falling back to template drafting. |

## Research Command Arguments

These arguments work with:

```bash
python3 main.py research
```

| Argument | Default | Options | Notes |
| --- | --- | --- | --- |
| `--topic` | Required | Any text | Topic to research. |
| `--audience` | `beginners` | Any text | Target viewer group. |
| `--style` | `faceless educational` | Any text | Channel/video style. |
| `--research-source` | `auto` | `auto`, `youtube`, `offline` | Choose whether to use YouTube data. |
| `--youtube-max-results` | `12` | Integer | Max results per YouTube search probe. |
| `--youtube-comments-per-video` | `4` | Integer | Top comments to sample for selected videos. |
| `--manual-brief` | None | JSON path | Load manual steering from a file. |
| `--topic-context` | Empty | Any text | Clarify ambiguous topics. |
| `--preferred-niche` | `auto` | `auto`, `pov_life_as`, `education`, `goal_instruction`, `review`, `random` | Bias or select a niche lane. |
| `--lock-preferred-niche` | Config | Flag | Strongly downranks ideas outside the preferred niche. |
| `--no-lock-preferred-niche` | Config | Flag | Keeps preferred niche as a soft bias. |
| `--language` | `auto` | `auto`, `english` | Reject mostly non-English title results when set to `english`. |
| `--content-type` | `both` | `both`, `shortform`, `midform`, `longform`, `scriptable` | Choose the video duration type to analyze. |
| `--target-age` | `general` | `general`, `adult`, `teens`, `kids` | Helps the relevance filter decide if kid-focused videos are noise. |
| `--avoid-kids-content` | Config | Flag | Reject kid-focused videos unless target age is kids. |
| `--allow-kids-content` | Config | Flag | Allow kid-focused videos. |
| `--include-keyword` | Empty | Repeatable text | Keep results containing these keywords. |
| `--exclude-keyword` | Empty | Repeatable text | Filter out unwanted meanings. |
| `--must-include-keyword` | Empty | Repeatable text | Explicit hard include keyword. |
| `--hard-exclude-keyword` | Empty | Repeatable text | Explicit hard exclude keyword. |
| `--seed-video` | Empty | Repeatable URL or ID | Include specific videos in research. |
| `--favor` | Empty | Repeatable text | Record preferences to favor. |
| `--avoid` | Empty | Repeatable text | Record preferences to avoid. |
| `--output` | Auto path | JSON path | Save `research.json` somewhere specific. |

## Ideas Command Arguments

These arguments work with:

```bash
python3 main.py ideas
```

| Argument | Default | Options | Notes |
| --- | --- | --- | --- |
| `--research` | Required | JSON path | Path to a `research.json` file. You can edit it before running this command. |
| `--count` | `ideas_per_run` from config | Integer | Number of final ideas to return. |
| `--output` | Same folder as research file | JSON path | Save `ideas.json` somewhere specific. |

## Status Arguments

These arguments work with:

```bash
python3 main.py llm-status
```

| Argument | Options | Notes |
| --- | --- | --- |
| `--provider` | `template`, `ollama`, `openai` | Checks readiness for a provider. |
| `--model` | Any model name | Mainly used for Ollama model checks. |

## Config

Defaults live in:

```text
config/settings.json
```

Important settings:

| Setting | What It Controls |
| --- | --- |
| `pipeline.default_audience` | Audience used when `--audience` is omitted. |
| `pipeline.default_style` | Style used when `--style` is omitted. |
| `pipeline.target_duration_minutes` | Target outline/script duration. |
| `pipeline.ideas_per_run` | Number of final ideas returned. |
| `pipeline.research_source` | Default research mode. |
| `pipeline.youtube_max_results` | Default YouTube result count per search. |
| `pipeline.youtube_comments_per_video` | Default comment sample size. |
| `pipeline.manual_research_brief` | Default manual steering object. |
| `models.default_provider` | Default script provider. |
| `models.providers.ollama.*` | Ollama endpoint, model, timeout, and generation settings. |

## Examples

### Basic Local Draft

```bash
python3 main.py run \
  --topic "make money with YouTube" \
  --audience "beginners" \
  --provider template
```

### YouTube Research

Requires `.env`:

```text
YOUTUBE_API_KEY=your_key_here
```

Run:

```bash
python3 main.py run \
  --topic "mistakes beginner investors make" \
  --research-source youtube \
  --youtube-max-results 10 \
  --youtube-comments-per-video 4
```

### Ambiguous Topic

```bash
python3 main.py run \
  --topic "Apples" \
  --topic-context "fruit, nutrition, farming" \
  --include-keyword "apple fruit" \
  --exclude-keyword iphone \
  --exclude-keyword macbook
```

### Force A Niche Lane

```bash
python3 main.py run \
  --topic "ancient Rome" \
  --preferred-niche pov_life_as
```

### Instructional Content

```bash
python3 main.py run \
  --topic "30 day AI tools plan" \
  --audience "busy agents" \
  --preferred-niche goal_instruction
```

### Product Or Service Review

```bash
python3 main.py run \
  --topic "AI video generators" \
  --preferred-niche review \
  --include-keyword review
```

### Use A Seed Video

```bash
python3 main.py run \
  --topic "personal finance myths" \
  --seed-video "https://www.youtube.com/watch?v=VIDEO_ID"
```

### Ollama Drafting

```bash
ollama pull llama3.1
python3 main.py llm-status --provider ollama --model llama3.1
python3 main.py run \
  --topic "make money with YouTube" \
  --provider ollama \
  --model llama3.1 \
  --llm-timeout 60
```

## Output Folder

Each run creates:

```text
workspace/projects/YYYYMMDD_HHMMSS_topic/
├── project_manifest.json
├── artifacts/
│   ├── research.json
│   ├── ideas.json
│   ├── outline.json
│   ├── script_blueprint.json
│   ├── script.json
│   └── critique.json
└── docs/
    ├── script.md
    ├── critique.md
    └── editing_brief.md
```

Use the JSON files for automation and the markdown files for human review.

## Tips

- Start by reading `research.json`. If research says `youtube_unavailable` or `missing_youtube_data`, the idea is not validated by YouTube yet.
- Use `--topic-context`, `--include-keyword`, and `--exclude-keyword` for vague topics. This matters a lot for topics like `Apple`, `Python`, `Java`, or `Shorts`.
- Use `--content-type scriptable` when your goal is a script. It favors midform and longform evidence instead of letting viral Shorts dominate the research.
- Use `--preferred-niche auto` when you want the market to guide the format. Use a specific niche when you already know your channel direction.
- Do not blindly trust high raw views. The useful signals are often `views_per_day`, `views_per_subscriber`, `comment_rate`, and `breakout_score`.
- Comments are optional on YouTube videos. Some videos have comments disabled, so missing `viewer_pains` does not always mean viewers have no pain.
- More YouTube results and comments can improve research, but they use more API quota.
- YouTube results are cached in `workspace/cache/youtube/`, so repeated runs with the same search plan can reuse data.
- Always fact-check claims before publishing, especially finance, health, legal, monetization, product pricing, and platform-policy claims.
- Use `template` while testing the pipeline. Use `ollama` when you want a more varied draft and have a local model ready.
- `script.md` is the human-readable script. `script.json` is better if you want to automate editing or voice generation later.

## Common Issues

| Issue | What To Check |
| --- | --- |
| YouTube research says unavailable | Add `YOUTUBE_API_KEY` to `.env`, check internet access, then rerun. |
| Apple topic returns tech content | Add `--include-keyword "apple fruit"` and `--exclude-keyword iphone`. |
| Ideas feel too broad | Add `--audience`, `--topic-context`, or force a `--preferred-niche`. |
| Ollama falls back to template | Run `python3 main.py llm-status --provider ollama --model llama3.1`. |
| Script includes claims that need proof | Check `fact_check_topics` and `claims_to_verify` in `research.json`. |

## Current Limitations

- OpenAI generation is not implemented yet.
- YouTube research depends on the YouTube Data API and quota.
- The template writer is deterministic, so it is reliable but less creative than an LLM.
- The pipeline creates drafts, not publish-ready factual authority. Human review and fact-checking are still required.
