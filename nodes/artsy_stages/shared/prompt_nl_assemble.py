"""Merge natural-language character, clothing, and scene text into prompt parts."""

from __future__ import annotations

import re
from typing import Any

from .character_assemble import (
    _all_hair_yaml_passthrough,
    _eyes_phrase,
    _hair_phrase,
    _is_passthrough,
    _join_natural,
    _skin_phrase,
    assemble_character_description,
    assemble_face_description,
    parse_character_yaml,
    yaml_trait_fields_passthrough,
)
from ..generic.loras import add_lora_text, empty_lora_stack
from ..generic.prompts import parts_from_character

_FOOTWEAR_IN_VIEW_TAGS = frozenset({"full_body"})
_FOOTWEAR_OUT_OF_VIEW_TAGS = frozenset(
    {
        "close_up",
        "cowboy_shot",
        "face",
        "medium_shot",
        "portrait",
        "upper_body",
        "waist_up",
    }
)
_FOOTWEAR_IN_VIEW_RE = re.compile(
    r"\b("
    r"full[\s_-]?body|"
    r"head to toe|"
    r"head to feet|"
    r"entire figure|"
    r"from head to"
    r")\b",
    re.IGNORECASE,
)
_FOOTWEAR_OUT_OF_VIEW_RE = re.compile(
    r"\b("
    r"cowboy[\s_-]?shot|"
    r"close[\s_-]?up|"
    r"closeup|"
    r"close frontal|"
    r"close range|"
    r"portrait|"
    r"waist[\s_-]?up|"
    r"upper[\s_-]?body|"
    r"medium[\s_-]?shot|"
    r"head[\s_-]?shot|"
    r"bust[\s_-]?shot|"
    r"mid[\s_-]?thigh|"
    r"knee to head"
    r")\b",
    re.IGNORECASE,
)


def _as_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _clothing_block(card: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(card, dict):
        return {}
    nested = card.get("clothing")
    if isinstance(nested, dict):
        return nested
    if any(key in card for key in ("upper_body", "lower_body", "footwear", "extra_front", "extra_rear")):
        return card
    return {}


def _normalize_match_text(value: str) -> str:
    return re.sub(r"\s+", " ", _as_text(value)).casefold()


def _perspective_card_for_text(perspective: str) -> dict[str, Any] | None:
    """Match resolved perspective text or a card id against generic perspective cards."""
    wanted = _normalize_match_text(perspective)
    if not wanted:
        return None
    try:
        from ..generic.scene_cards import index_scene_cards

        index = index_scene_cards("generic_perspective")
    except (OSError, ValueError):
        return None
    for card in index.values():
        if _as_text(card.get("kind")).lower() == "group":
            continue
        card_id = _normalize_match_text(_as_text(card.get("id")))
        prompt = _normalize_match_text(_as_text(card.get("prompt")))
        if wanted == card_id or (prompt and wanted == prompt):
            return card
    return None


def footwear_visible_for_perspective(perspective: str) -> bool:
    """Return False when the shot crops the feet out of frame."""
    text = _as_text(perspective)
    if not text:
        return True
    card = _perspective_card_for_text(text)
    tags = {_as_text(tag).lower() for tag in (card.get("tags") or [])} if card else set()
    if tags & _FOOTWEAR_IN_VIEW_TAGS:
        return True
    if tags & _FOOTWEAR_OUT_OF_VIEW_TAGS:
        return False
    haystack = text
    if card:
        haystack = f"{_as_text(card.get('id'))} {_as_text(card.get('prompt'))} {text}"
    if _FOOTWEAR_IN_VIEW_RE.search(haystack):
        return True
    if _FOOTWEAR_OUT_OF_VIEW_RE.search(haystack):
        return False
    return True


def clothing_description_from_card(
    card: dict[str, Any] | None,
    *,
    include_rear: bool = True,
    include_footwear: bool = True,
) -> str:
    """Join natural-language clothing slots from a CLOTHING_CARD."""
    block = _clothing_block(card)
    rear = _as_text(block.get("extra_rear")) if include_rear else ""
    footwear = _as_text(block.get("footwear")) if include_footwear else ""
    card_extra = _as_text(card.get("extra")) if isinstance(card, dict) else ""
    return _join_natural(
        _as_text(block.get("upper_body")),
        _as_text(block.get("lower_body")),
        _as_text(block.get("extra_front")),
        rear,
        footwear,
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


def _resolve_trait_fields(
    yaml_data: dict[str, Any],
    card_parts: dict[str, str],
) -> dict[str, str]:
    """Per-trait merge: passthrough YAML fields keep character card text."""
    if _is_passthrough(yaml_data.get("eyes")):
        eyecolor = _as_text(card_parts.get("eyecolor"))
    else:
        eyecolor = _eyes_phrase(_as_text(yaml_data.get("eyes")))
    if _is_passthrough(yaml_data.get("skin")):
        skin = _as_text(card_parts.get("skin"))
    else:
        skin = _skin_phrase(_as_text(yaml_data.get("skin")))
    if _all_hair_yaml_passthrough(yaml_data):
        hair = _as_text(card_parts.get("hair"))
    else:
        hair_text = _hair_phrase(yaml_data)
        hair = hair_text.capitalize() if hair_text else _as_text(card_parts.get("hair"))
    return {"eyecolor": eyecolor, "skin": skin, "hair": hair}


def _resolve_face_description(
    yaml_data: dict[str, Any],
    character_card: dict[str, Any] | None,
) -> str:
    card_parts = parts_from_character(character_card, include_trigger=False) if isinstance(character_card, dict) else {}
    if _is_passthrough(yaml_data.get("eyes")):
        eyes = _as_text(card_parts.get("eyecolor"))
    else:
        eyes = _eyes_phrase(_as_text(yaml_data.get("eyes")))
    if _is_passthrough(yaml_data.get("skin")):
        skin = _as_text(card_parts.get("skin"))
    else:
        skin = _skin_phrase(_as_text(yaml_data.get("skin")))
    bits = [part for part in (eyes, skin) if part]
    if not bits:
        return ""
    return " and ".join(bits).capitalize() + "."


def _resolve_character_block(
    yaml_data: dict[str, Any],
    character_card: dict[str, Any],
    *,
    include_trigger: bool = True,
) -> str:
    card_parts = parts_from_character(character_card, include_trigger=include_trigger)
    if yaml_trait_fields_passthrough(yaml_data):
        return _join_natural(
            _as_text(card_parts.get("character")),
            _as_text(card_parts.get("body")),
            _as_text(card_parts.get("extra")),
        )
    appearance = assemble_character_description(yaml_data)
    return _join_natural(
        _as_text(card_parts.get("character")),
        appearance,
        _as_text(card_parts.get("body")),
        _as_text(card_parts.get("extra")),
    )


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
    perspective_in_extra: bool = True,
) -> dict[str, str]:
    """Build PROMPT_PARTS-compatible fields for natural-language base templates."""
    yaml_data = parse_character_yaml(character_yaml)
    yaml_present = bool(_as_text(character_yaml))
    card_active = _character_card_active(character_card)
    if yaml_present and card_active and isinstance(character_card, dict):
        card_parts = parts_from_character(character_card, include_trigger=True)
        traits = _resolve_trait_fields(yaml_data, card_parts)
        character = _resolve_character_block(yaml_data, character_card, include_trigger=True)
    elif yaml_present:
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
    include_footwear = footwear_visible_for_perspective(perspective)
    clothing = clothing_description_from_card(clothing_source, include_footwear=include_footwear)
    pose_text = _as_text(pose)
    perspective_text = _as_text(perspective)
    expression_text = _as_text(expression)
    location_text = _as_text(location)
    free_extra = _as_text(extra)
    style = _as_text(style_prompt)
    merged_extra = _join_natural(
        perspective_text if perspective_in_extra else "",
        character,
        clothing,
        pose_text,
        expression_text,
        location_text,
        free_extra,
    )
    footwear = _as_text(_clothing_block(clothing_source).get("footwear")) if include_footwear else ""
    return {
        "style_prompt": style,
        "character": character,
        "clothing": clothing,
        "footwear": footwear,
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
    yaml_present = bool(_as_text(character_yaml))
    if yaml_present and _character_card_active(character_card):
        face = _resolve_face_description(yaml_data, character_card)
    elif yaml_present:
        face = assemble_face_description(yaml_data)
    elif _character_card_active(character_card) and isinstance(character_card, dict):
        face = _face_from_card_traits(character_card)
    else:
        face = ""
    return _join_natural(_as_text(style_prompt), face, _as_text(expression))