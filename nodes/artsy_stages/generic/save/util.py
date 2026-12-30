"""Small coercion and naming helpers for save resolution."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from ..loras import parse_lora_tags
from .constants import UNSAFE_SEGMENT


def as_text(value: Any) -> str:
    """Coerce a value to a stripped string."""
    if value is None:
        return ""
    return str(value).strip()


def as_bool(value: Any, default: bool = False) -> bool:
    """Coerce a widget value to bool."""
    if isinstance(value, bool):
        return value
    if value in (None, ""):
        return default
    if isinstance(value, (int, float)):
        return bool(value)
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def format_weight(weight: float) -> str:
    """Format a LoRA weight without trailing zeros."""
    text = f"{float(weight):.4f}".rstrip("0").rstrip(".")
    return text or "0"


def sanitize_segment(value: str, fallback: str = "item") -> str:
    """Return a Windows-safe path segment."""
    text = UNSAFE_SEGMENT.sub("_", as_text(value)).replace(" ", "_")
    text = re.sub(r"_+", "_", text).strip(" ._")
    return text or fallback


def first_lora_weight(text: str) -> float | None:
    """Return the first LoRA weight in a tag string, if any."""
    tags = parse_lora_tags(text or "")
    if not tags:
        if as_text(text):
            return 1.0
        return None
    return float(tags[0]["model_weight"])


def first_lora_name(text: str) -> str:
    """Return the first LoRA name in a tag or bare filename."""
    tags = parse_lora_tags(text or "")
    if tags:
        return as_text(tags[0]["name"])
    raw = as_text(text)
    if not raw:
        return ""
    return Path(raw.replace("\\", "/")).stem


def card_id(card: dict[str, Any] | None, fallback: str) -> str:
    """Return a card id, then name, then fallback."""
    if not isinstance(card, dict):
        return fallback
    return as_text(card.get("id")) or as_text(card.get("name")) or fallback


def checkpoint_stem(name: str) -> str:
    """Return a checkpoint filename stem."""
    raw = as_text(name).replace("\\", "/")
    if not raw:
        return "checkpoint"
    return Path(raw).stem or "checkpoint"


def filename_stem(value: str, fallback: str) -> str:
    """Return a sanitized file or card stem for gallery tokens."""
    raw = as_text(value).replace("\\", "/")
    if not raw:
        return fallback
    return sanitize_segment(Path(raw).stem or raw, fallback)