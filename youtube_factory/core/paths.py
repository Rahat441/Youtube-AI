"""Path helpers for the local workspace."""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = PROJECT_ROOT / "config" / "settings.json"


def load_settings() -> dict[str, Any]:
    """Load project settings."""
    with CONFIG_PATH.open("r", encoding="utf-8") as file:
        return json.load(file)


def slugify(value: str, max_length: int = 70) -> str:
    """Convert user-facing names into readable folder-safe slugs."""
    value = value.strip().lower()
    value = re.sub(r"[^a-z0-9]+", "-", value)
    value = re.sub(r"-{2,}", "-", value).strip("-")
    if not value:
        value = "untitled"
    return value[:max_length].strip("-")


def timestamp() -> str:
    """Return a compact timestamp for artifact names."""
    return datetime.now().strftime("%Y%m%d_%H%M%S")


class Workspace:
    """Owns paths for generated artifacts and projects."""

    def __init__(self, settings: dict[str, Any] | None = None):
        self.settings = settings or load_settings()
        workspace = self.settings.get("workspace", {})
        self.root = PROJECT_ROOT / workspace.get("root", "workspace")
        self.projects = PROJECT_ROOT / workspace.get("projects", "workspace/projects")
        self.artifacts = PROJECT_ROOT / workspace.get("artifacts", "workspace/artifacts")

    def ensure(self) -> None:
        """Create standard workspace directories."""
        self.root.mkdir(parents=True, exist_ok=True)
        self.projects.mkdir(parents=True, exist_ok=True)
        self.artifacts.mkdir(parents=True, exist_ok=True)

    def new_project_dir(self, topic: str) -> Path:
        """Create a timestamped project folder for a topic."""
        self.ensure()
        base = self.projects / f"{timestamp()}_{slugify(topic)}"
        path = base
        suffix = 2
        while path.exists():
            path = Path(f"{base}_{suffix}")
            suffix += 1
        path.mkdir(parents=True, exist_ok=True)
        return path


def write_json(path: Path, data: dict[str, Any] | list[Any]) -> Path:
    """Write JSON with stable formatting."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        json.dump(data, file, indent=2, ensure_ascii=False)
        file.write("\n")
    return path


def write_text(path: Path, content: str) -> Path:
    """Write text content."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        file.write(content)
    return path
