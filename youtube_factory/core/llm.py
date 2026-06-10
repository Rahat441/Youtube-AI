"""LLM provider abstraction.

The client keeps model/provider details out of the agents. The app can run with
the deterministic template fallback, then switch to Ollama or another provider
without rewriting each agent.
"""

from __future__ import annotations

import json
import os
import socket
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any


@dataclass
class LLMResult:
    """A model response plus operational metadata."""

    ok: bool
    provider: str
    model: str | None
    text: str
    error: str | None = None


class LLMClient:
    """Generate text through a configured provider."""

    def __init__(
        self,
        settings: dict[str, Any],
        provider: str | None = None,
        model: str | None = None,
        timeout_seconds: int | None = None,
    ):
        model_settings = settings.get("models", {})
        providers = model_settings.get("providers", {})

        self.provider = provider or model_settings.get("default_provider", "template")
        self.provider_config = providers.get(self.provider, {})
        self.model = model or self.provider_config.get("model")
        self.timeout_seconds = int(
            timeout_seconds
            or self.provider_config.get("timeout_seconds")
            or 60
        )

    def is_template(self) -> bool:
        """Return whether the selected provider is the deterministic fallback."""
        return self.provider == "template"

    def status(self) -> dict[str, Any]:
        """Return provider readiness without raising."""
        if self.provider == "template":
            return {
                "provider": "template",
                "ready": True,
                "message": "Template provider is built in and always available.",
            }

        if self.provider == "ollama":
            return self._ollama_status()

        if self.provider == "openai":
            api_key_env = self.provider_config.get("api_key_env", "OPENAI_API_KEY")
            return {
                "provider": "openai",
                "ready": bool(os.getenv(api_key_env)),
                "message": f"Environment variable {api_key_env} is required.",
            }

        return {
            "provider": self.provider,
            "ready": False,
            "message": f"Unsupported provider: {self.provider}",
        }

    def generate_text(self, system: str, user: str) -> LLMResult:
        """Generate a text response."""
        if self.provider == "template":
            return LLMResult(
                ok=False,
                provider="template",
                model=None,
                text="",
                error="Template provider does not generate model text.",
            )

        if self.provider == "ollama":
            return self._generate_with_ollama(system=system, user=user)

        return LLMResult(
            ok=False,
            provider=self.provider,
            model=self.model,
            text="",
            error=f"Provider not implemented yet: {self.provider}",
        )

    def _ollama_status(self) -> dict[str, Any]:
        endpoint = self.provider_config.get("endpoint", "http://localhost:11434")
        url = f"{endpoint.rstrip('/')}/api/tags"
        try:
            request = urllib.request.Request(url, method="GET")
            with urllib.request.urlopen(request, timeout=5) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
            return {
                "provider": "ollama",
                "ready": False,
                "message": f"Ollama is not reachable at {endpoint}: {error}",
            }

        models = [item.get("name") for item in payload.get("models", [])]
        requested = self.model or self.provider_config.get("model")
        matched_model = self._match_ollama_model(requested, models)
        ready = bool(matched_model) if requested else bool(models)
        return {
            "provider": "ollama",
            "ready": ready,
            "endpoint": endpoint,
            "model": requested,
            "matched_model": matched_model,
            "available_models": models,
            "message": "Ollama is reachable." if ready else f"Model not found: {requested}",
        }

    def _match_ollama_model(self, requested: str | None, models: list[str | None]) -> str | None:
        """Match Ollama model names with or without the :latest tag."""
        if not requested:
            return None

        available = [model for model in models if model]
        if requested in available:
            return requested

        latest_name = f"{requested}:latest"
        if latest_name in available:
            return latest_name

        for model in available:
            if model.split(":", 1)[0] == requested:
                return model

        return None

    def _generate_with_ollama(self, system: str, user: str) -> LLMResult:
        endpoint = self.provider_config.get("endpoint", "http://localhost:11434")
        model = self.model or self.provider_config.get("model", "llama3.1")
        prompt = f"{system.strip()}\n\nUSER REQUEST:\n{user.strip()}"
        body = {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": self.provider_config.get("temperature", 0.7),
                "num_ctx": self.provider_config.get("num_ctx", 8192),
                "num_predict": self.provider_config.get("num_predict", 1400),
            },
        }
        request = urllib.request.Request(
            f"{endpoint.rstrip('/')}/api/generate",
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, socket.timeout, json.JSONDecodeError) as error:
            return LLMResult(
                ok=False,
                provider="ollama",
                model=model,
                text="",
                error=f"Ollama generation failed or timed out after {self.timeout_seconds}s: {error}",
            )

        text = payload.get("response", "").strip()
        if not text:
            return LLMResult(
                ok=False,
                provider="ollama",
                model=model,
                text="",
                error="Ollama returned an empty response.",
            )

        return LLMResult(ok=True, provider="ollama", model=model, text=text)
