"""Merge natural-language character, clothing, and scene text into prompt parts."""

from __future__ import annotations

from typing import Any

from .character_assemble import (
    _eyes_phrase,
    _hair_phrase,
    _join_natural,
    _skin_phrase,
    assemble_character_description,
    assemble_face_description,
    parse_character_yaml,
)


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


def _trait_fields_from_yaml(character_yaml: str) -> dict[str, str]:
    data = parse_character_yaml(character_yaml)
    if not data:
        return {"eyecolor": "", "skin": "", "hair": ""}
    hair = _hair_phrase(data)
    return {
        "eyecolor": _eyes_phrase(_as_text(data.get("eyes"))),
        "skin": _skin_phrase(_as_text(data.get("skin"))),
        "hair": hair.capitalize() if hair else "",
    }


def build_natural_language_prompt_parts(
    *,
    character_yaml: str = "",
    clothing_card: dict[str, Any] | None = None,
    pose: str = "",
    perspective: str = "",
    expression: str = "",
    style_prompt: str = "",
    extra: str = "",
) -> dict[str, str]:
    """Build PROMPT_PARTS-compatible fields for natural-language base templates."""
    traits = _trait_fields_from_yaml(character_yaml)
    character = assemble_character_description(parse_character_yaml(character_yaml))
    clothing = clothing_description_from_card(clothing_card)
    pose_text = _as_text(pose)
    perspective_text = _as_text(perspective)
    expression_text = _as_text(expression)
    free_extra = _as_text(extra)
    style = _as_text(style_prompt)
    merged_extra = _join_natural(character, clothing, pose_text, perspective_text, expression_text, free_extra)
    return {
        "style_prompt": style,
        "character": character,
        "clothing": clothing,
        "footwear": _as_text(_clothing_block(clothing_card).get("footwear")),
        "pose": pose_text,
        "perspective": perspective_text,
        "expression": expression_text,
        "eyecolor": traits["eyecolor"],
        "skin": traits["skin"],
        "hair": traits["hair"],
        "extra": merged_extra,
    }


def build_face_natural_language_prompt(
    *,
    character_yaml: str = "",
    expression: str = "",
    style_prompt: str = "",
) -> str:
    """Face detailer text: style, eyes/skin from traits YAML, and expression (no hair or body)."""
    face = assemble_face_description(parse_character_yaml(character_yaml))
    return _join_natural(_as_text(style_prompt), face, _as_text(expression))