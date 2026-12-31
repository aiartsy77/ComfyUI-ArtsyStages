"""Small helpers for style/extra prompt cards."""

from __future__ import annotations

from typing import Any

from .cards import load_scene_card
from .registry import empty_scene_card
from .util import as_text

def empty_style_prompt_card() -> dict[str, Any]:
    """Return an empty style prompt card."""
    return empty_scene_card("style_prompt")


def style_prompt_card_text(card: dict[str, Any] | None) -> str:
    """Return the prompt phrase stored on a style prompt card."""
    if not isinstance(card, dict):
        return ""
    return as_text(card.get("prompt"))


def load_style_prompt_card_choice(value: str) -> dict[str, Any]:
    """Load a style prompt card, or return an empty card when no path is set."""
    if not as_text(value):
        return empty_style_prompt_card()
    return load_scene_card("style_prompt", value)


def extra_card_text(card: dict[str, Any] | None) -> str:
    """Return the extra snippet stored on an extra card."""
    if not isinstance(card, dict):
        return ""
    return as_text(card.get("prompt"))
