"""Merge natural-language character, clothing, and scene text into prompt parts."""

from __future__ import annotations

from typing import Any

from .character_assemble import _join_natural


def _as_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _clothing_block(card: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(card, dict):
        return {}
    nested = card.get("clothing")
    return nested if isinstance(nested, dict) else {}


def clothing_description_from_card(
    card: dict[str, Any] | None,
    *,
    include_rear: bool = True,
) -> str:
    """Join natural-language clothing slots from a CLOTHING_CARD."""
    block = _clothing_block(card)
    rear = _as_text(block.get("extra_rear")) if include_rear else ""
    card_extra = _as_text(card.get("extra")) if isinstance(card, dict) else ""
    return _join_natural(
        _as_text(block.get("upper_body")),
        _as_text(block.get("lower_body")),
        _as_text(block.get("extra_front")),
        rear,
        _as_text(block.get("footwear")),
        card_extra,
    )


def scene_description_block(
    scene_description: str = "",
    *,
    pose: str = "",
    perspective: str = "",
    expression: str = "",
) -> str:
    """Prefer a resolved scene `description`; otherwise join pose/perspective/expression."""
    combined = _as_text(scene_description)
    if combined:
        return combined
    return _join_natural(pose, perspective, expression)


def build_natural_language_prompt_parts(
    *,
    character_description: str = "",
    clothing_card: dict[str, Any] | None = None,
    scene_description: str = "",
    pose: str = "",
    perspective: str = "",
    expression: str = "",
    style_prompt: str = "",
    extra: str = "",
    merge_all_into_extra: bool = True,
) -> dict[str, str]:
    """Build PROMPT_PARTS-compatible fields for natural-language base templates."""
    character = _as_text(character_description)
    clothing = clothing_description_from_card(clothing_card)
    scene = scene_description_block(
        scene_description,
        pose=pose,
        perspective=perspective,
        expression=expression,
    )
    free_extra = _as_text(extra)
    style = _as_text(style_prompt)
    if merge_all_into_extra:
        merged_extra = _join_natural(character, clothing, scene, free_extra)
    else:
        merged_extra = _join_natural(scene, free_extra)
    return {
        "style_prompt": style,
        "character": character,
        "clothing": clothing,
        "footwear": _as_text(_clothing_block(clothing_card).get("footwear")),
        "pose": _as_text(pose),
        "perspective": _as_text(perspective),
        "expression": _as_text(expression),
        "extra": merged_extra,
    }