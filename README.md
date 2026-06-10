# YouTube AI Factory v2

Local-first faceless YouTube production pipeline.

This version is built around structured artifacts instead of loose template text. Each agent receives a clear input, produces a JSON artifact, and the next stage builds on that artifact.

## Pipeline

```text
research -> ideas -> outline -> script -> critique -> project package
```

## Quick Start

```bash
cd Youtube-Ai_v2
python main.py run --topic "make money with YouTube" --audience "beginners"
```

Generated work is saved under:

```text
workspace/projects/
```

## Current Scope

The first build is offline and deterministic. It does not require paid APIs or internet access.

Implemented agents:

- `ResearchAgent`: builds an audience/search/angle brief.
- `IdeaAgent`: creates and scores video ideas from the research brief.
- `OutlineAgent`: designs the video structure and retention flow.
- `ScriptAgent`: writes a structured script from the outline.
- `CritiqueAgent`: scores the script with a rubric and creates rewrite guidance.
- `PackageAgent`: saves an editing-ready project folder.

## LLM Providers

The app now has an `LLMClient` layer:

```text
Agent -> LLMClient -> provider
```

The default provider is `template`, which is free and built in.

```bash
python main.py llm-status --provider template
python main.py run --topic "make money with YouTube" --provider template
```

### Ollama

Ollama is optional. It lets the app use local models on your computer.

Install Ollama from:

```text
https://ollama.com/download
```

Then download a model:

```bash
ollama pull llama3.1
```

Make sure Ollama is running, then check status:

```bash
python main.py llm-status --provider ollama --model llama3.1
```

Run the pipeline with Ollama:

```bash
python3 main.py run \
  --topic "make money with YouTube" \
  --audience "beginners" \
  --provider ollama \
  --model llama3.1 \
  --llm-timeout 60
```

If Ollama is not installed, not running, or the model is missing, the app falls back to the template script writer and records the fallback reason in `script.json`.

The first Ollama request can be slow because the model has to load into memory. You can warm it up outside the app:

```bash
ollama run llama3.1 "Write one sentence."
```

## Output Files

Each run creates a timestamped project:

```text
workspace/projects/YYYYMMDD_HHMMSS_topic/
├── project_manifest.json
├── artifacts/
│   ├── research.json
│   ├── ideas.json
│   ├── outline.json
│   ├── script.json
│   └── critique.json
└── docs/
    ├── script.md
    ├── critique.md
    └── editing_brief.md
```

## Critique Scoring

The critique score is rubric-based:

- Hook strength: 20
- Clarity: 10
- Specificity: 15
- Retention flow: 15
- Duration/depth: 10
- Audience fit: 10
- Actionability: 10
- Credibility: 5
- CTA quality: 5

Later provider integrations can plug into the same agent contracts:

- Ollama
- OpenAI
- Pexels/Pixabay
- Piper/gTTS/ElevenLabs
