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
from ..generic.loras import add_lora_text, empty_lora_stack
from ..generic.prompts import parts_from_character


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


def character_card_lora_stack(character_card: dict[str, Any] | None) -> dict[str, Any]:
    """Build a LORA_STACK from a character card's lora and trigger fields."""
    stack = empty_lora_stack()
    if isinstance(character_card, dict):
        add_lora_text(
            stack,
            "character",
            _as_text(character_card.get("lora")),
            _as_text(character_card.get("trigger")),
        )
    return stack


def _character_card_active(character_card: dict[str, Any] | None) -> bool:
    if not isinstance(character_card, dict):
        return False
    return bool(
        _as_text(character_card.get("id"))
        or _as_text(character_card.get("name"))
        or _as_text(character_card.get("lora"))
        or _as_text(character_card.get("trigger"))
    )


def _face_from_card_traits(character_card: dict[str, Any]) -> str:
    traits = character_card.get("traits")
    if not isinstance(traits, dict):
        return ""
    bits = [_as_text(traits.get("eyes")), _as_text(traits.get("skin"))]
    cleaned = [part for part in bits if part]
    if not cleaned:
        return ""
    return ". ".join(cleaned) + "."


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
    character_card: dict[str, Any] | None = None,
    clothing_card: dict[str, Any] | None = None,
    pose: str = "",
    perspective: str = "",
    expression: str = "",
    location: str = "",
    style_prompt: str = "",
    extra: str = "",
) -> dict[str, str]:
    """Build PROMPT_PARTS-compatible fields for natural-language base templates."""
    yaml_data = parse_character_yaml(character_yaml)
    yaml_traits = bool(yaml_data)
    card_active = _character_card_active(character_card)
    if yaml_traits:
        traits = _trait_fields_from_yaml(character_yaml)
        character = assemble_character_description(yaml_data)
    elif card_active and isinstance(character_card, dict):
        card_parts = parts_from_character(character_card, include_trigger=True)
        character = _join_natural(card_parts["character"], card_parts["body"], card_parts.get("extra", ""))
        traits = {
            "eyecolor": card_parts["eyecolor"],
            "skin": card_parts["skin"],
            "hair": card_parts["hair"],
        }
    else:
        traits = {"eyecolor": "", "skin": "", "hair": ""}
        character = ""
    clothing_source: dict[str, Any] | None
    if clothing_card is not None:
        clothing_source = clothing_card
    elif card_active and isinstance(character_card, dict):
        clothing_source = character_card
    else:
        clothing_source = None
    clothing = clothing_description_from_card(clothing_source)
    pose_text = _as_text(pose)
    perspective_text = _as_text(perspective)
    expression_text = _as_text(expression)
    location_text = _as_text(location)
    free_extra = _as_text(extra)
    style = _as_text(style_prompt)
    merged_extra = _join_natural(
        character,
        clothing,
        pose_text,
        perspective_text,
        expression_text,
        location_text,
        free_extra,
    )
    return {
        "style_prompt": style,
        "character": character,
        "clothing": clothing,
        "footwear": _as_text(_clothing_block(clothing_source).get("footwear")),
        "pose": pose_text,
        "perspective": perspective_text,
        "expression": expression_text,
        "location": location_text,
        "eyecolor": traits["eyecolor"],
        "skin": traits["skin"],
        "hair": traits["hair"],
        "extra": merged_extra,
    }


def build_face_natural_language_prompt(
    *,
    character_yaml: str = "",
    character_card: dict[str, Any] | None = None,
    expression: str = "",
    style_prompt: str = "",
) -> str:
    """Face detailer text: style, eyes/skin from traits YAML, and expression (no hair or body)."""
    yaml_data = parse_character_yaml(character_yaml)
    if yaml_data:
        face = assemble_face_description(yaml_data)
    elif _character_card_active(character_card) and isinstance(character_card, dict):
        face = _face_from_card_traits(character_card)
    else:
        face = ""
    return _join_natural(_as_text(style_prompt), face, _as_text(expression))