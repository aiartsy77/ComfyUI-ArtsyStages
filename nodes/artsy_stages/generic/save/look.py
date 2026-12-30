"""Stage look labels: style, substrate, checkpoint, and mixed markers."""

from __future__ import annotations

from typing import Any

from ..style_cards import (
    is_none_substrate_choice,
    load_style_card,
    resolve_style_selection,
    style_selection_with_weight_override,
)
from .util import as_text, card_id, checkpoint_stem, format_weight, sanitize_segment


def style_entries(selection: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Return style selection entries."""
    if not isinstance(selection, dict):
        return []
    entries = selection.get("entries")
    return [item for item in entries if isinstance(item, dict)] if isinstance(entries, list) else []


def format_style_label(selection: dict[str, Any] | None, *, with_weight: bool) -> str:
    """Build a compact style label from selected style cards."""
    entries = style_entries(selection)
    if not entries:
        return "vanilla"
    parts: list[str] = []
    for item in entries:
        ident = sanitize_segment(as_text(item.get("id")) or as_text(item.get("name")), "style")
        if with_weight:
            ident = f"{ident}_{format_weight(float(item.get('weight') or 1.0))}"
        parts.append(ident)
    joined = "+".join(parts)
    if len(parts) == 1 or len(joined) <= 40:
        return joined
    extra = len(parts) - 1
    return f"{parts[0]}+{extra}"


def with_weight(label: str, weight: float | None) -> str:
    """Append a weight to a filename label when a LoRA weight is present."""
    if weight is None:
        return label
    return f"{label}_{format_weight(weight)}"


def mark_mixed(label: str, mixed: bool) -> str:
    """Append the non-uniform stage marker when needed."""
    return f"{label}~" if mixed else label


def stage_style_selection(
    settings: dict[str, Any],
    base_selection: dict[str, Any] | None,
) -> dict[str, Any]:
    """Return the style selection used by one stage."""
    if settings.get("override_style"):
        selection = resolve_style_selection(settings.get("style_selection") or "[]")
    else:
        selection = base_selection if isinstance(base_selection, dict) else {"entries": []}
    return style_selection_with_weight_override(
        selection,
        override=bool(settings.get("override_style_weight")),
        weight=float(settings.get("style_weight") or 1.0),
    )


def stage_substrate_id(settings: dict[str, Any], base_substrate: dict[str, Any] | None) -> str:
    """Return the substrate id used by one stage."""
    if settings.get("override_substrate"):
        choice = as_text(settings.get("substrate"))
        if is_none_substrate_choice(choice):
            return "none"
        card = load_style_card("substrate", choice)
        return card_id(card, "substrate")
    return card_id(base_substrate, "none")


def stage_checkpoint(settings: dict[str, Any], base_checkpoint: str) -> str:
    """Return the checkpoint used by one stage."""
    if settings.get("override_checkpoint") and as_text(settings.get("checkpoint")):
        return checkpoint_stem(settings["checkpoint"])
    return checkpoint_stem(base_checkpoint)


def effective_weight(
    settings: dict[str, Any] | None,
    *,
    override_key: str,
    value_key: str,
    base_weight: float | None,
) -> float | None:
    """Return a stage LoRA weight after applying an optional override."""
    if base_weight is None:
        if settings and settings.get(override_key):
            return float(settings.get(value_key) or 0.0)
        return None
    if settings and settings.get(override_key):
        return float(settings.get(value_key) or 0.0)
    return base_weight


def look_key(
    checkpoint: str,
    substrate: str,
    style: str,
) -> str:
    """Join checkpoint, substrate, and style into a look label."""
    return "_".join(
        (
            sanitize_segment(checkpoint, "checkpoint"),
            sanitize_segment(substrate, "none"),
            sanitize_segment(style, "vanilla"),
        )
    )