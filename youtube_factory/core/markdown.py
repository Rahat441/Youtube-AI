"""Markdown formatting helpers."""

from __future__ import annotations


def bullet_list(items: list[str]) -> str:
    """Render a simple Markdown bullet list."""
    return "\n".join(f"- {item}" for item in items)


def numbered_list(items: list[str]) -> str:
    """Render a simple Markdown numbered list."""
    return "\n".join(f"{index}. {item}" for index, item in enumerate(items, 1))

