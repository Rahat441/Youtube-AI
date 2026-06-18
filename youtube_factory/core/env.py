"""Environment loading without extra dependencies."""

from __future__ import annotations

import os
from pathlib import Path

from youtube_factory.core.paths import PROJECT_ROOT


def load_dotenv(path: Path | None = None) -> None:
    """Load simple KEY=value lines into the process environment."""
    env_path = path or PROJECT_ROOT / ".env"
    if not env_path.exists():
        return

    with env_path.open("r", encoding="utf-8") as file:
        for raw_line in file:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value

