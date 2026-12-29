"""Convert danbooru-style tag prompts to short natural-language phrases."""

from __future__ import annotations

import re
from typing import Any


def _as_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def humanize_tag(tag: str) -> str:
    """Turn a single tag into readable words."""
    text = _as_text(tag).replace("_", " ")
    return re.sub(r"\s+", " ", text).strip()


def danbooru_tags_to_natural(prompt: str, role: str) -> str:
    """Best-effort tag list → one natural-language sentence."""
    parts = [humanize_tag(part) for part in (prompt or "").split(",") if _as_text(part)]
    if not parts:
        return ""
    joined = ", ".join(parts)
    wanted = _as_text(role).lower()
    if wanted == "perspective":
        return f"The shot uses {joined}."
    if wanted == "expression":
        lower = joined.lower()
        if any(lower.startswith(prefix) for prefix in ("smile", "grin", "frown", "pout", "neutral")):
            return f"She has {joined}."
        return f"Her expression shows {joined}."
    lower_lead = parts[0].lower()
    if any(
        lower_lead.startswith(prefix)
        for prefix in (
            "standing",
            "sitting",
            "lying",
            "kneeling",
            "on all fours",
            "walking",
            "running",
            "leaning",
            "crouching",
            "bending",
        )
    ):
        body = parts[0]
        if len(parts) > 1:
            body = f"{body}, {', '.join(parts[1:])}"
        return f"She is {body}."
    return f"Pose: {joined}."