"""Compile flat character trait YAML into natural-language appearance text."""

from __future__ import annotations

from typing import Any

import yaml

from ..illustrious.character_traits import (
    BREAST_SIZES,
    HAIR_BANGS,
    HAIR_COLORS,
    HAIR_LENGTHS,
    HAIR_STYLES,
    SKIN_OPTIONS,
)

NONE = "none"
SKIP = "skip"
PASSTHROUGH = "passthrough"

BREAST_NATURAL = {
    "small": "a petite bust, small sized breasts",
    "medium": "a medium bust, medium sized breasts",
    "large": "a large bust, large sized breasts",
    "huge": "a very large bust, huge sized breasts",
    "massive": "an exceptionally large bust, massive sized breasts",
}

SKIN_NATURAL = {
    "white": "fair white skin",
    "caucasian": "a fair complexion",
    "pale": "pale skin",
    "fair": "fair skin",
    "light": "light skin",
    "tanned": "tanned skin",
    "olive": "olive skin",
    "brown": "brown skin",
    "dark": "dark skin",
    "black": "deep dark skin",
}

HAIR_STYLE_NATURAL = {
    "straight": "straight",
    "wavy": "wavy",
    "curly": "curly",
    "large curls": "large curls",
    "ponytail": "in a ponytail",
    "drill ponytail": "in a drill ponytail",
    "twin tails": "in twin tails",
    "twin drills": "in twin drills",
    "twin buns": "in twin buns",
    "single braid": "in a braid",
    "updo hair": "in an updo",
}

BANGS_NATURAL = {bang: bang for bang in HAIR_BANGS}


def _as_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _is_passthrough(value: Any) -> bool:
    key = _as_text(value).lower()
    return key in ("", PASSTHROUGH, SKIP)


def _join_natural(*parts: str) -> str:
    cleaned = [part.strip().rstrip(".") for part in parts if part and part.strip()]
    return ". ".join(cleaned) + ("." if cleaned else "")


def parse_character_yaml(text: str) -> dict[str, Any]:
    """Parse flat character YAML from Build Character Traits."""
    raw = _as_text(text)
    if not raw:
        return {}
    loaded = yaml.safe_load(raw)
    return loaded if isinstance(loaded, dict) else {}


def _eyes_phrase(eyes: str) -> str:
    key = _as_text(eyes).lower()
    if not key or _is_passthrough(key):
        return ""
    return f"{key} eyes"


def _skin_phrase(skin: str) -> str:
    key = _as_text(skin).lower()
    if not key or key in (NONE, SKIP) or _is_passthrough(key):
        return ""
    if key in SKIN_NATURAL:
        return SKIN_NATURAL[key]
    legacy = SKIN_OPTIONS.get(key, "")
    if legacy:
        return legacy.replace("dark-skinned female", "dark skin")
    return f"{key.replace('_', ' ')} skin"


def _hair_phrase(data: dict[str, Any]) -> str:
    length = _as_text(data.get("hair_length")).lower()
    color = _as_text(data.get("hair_color")).lower()
    style = _as_text(data.get("hair_style")).lower()
    bangs = _as_text(data.get("bangs")).lower()
    beautifully_styled = bool(data.get("beautifully_styled"))
    if length in (NONE, PASSTHROUGH):
        length = ""
    if style in (NONE, PASSTHROUGH):
        style = ""
    if bangs in (NONE, PASSTHROUGH):
        bangs = ""
    if color in (PASSTHROUGH,):
        color = ""
    lead: list[str] = []
    if length:
        lead.append(length)
    if color:
        lead.append(color)
    if lead:
        text = f"{' '.join(lead)} hair"
    elif color:
        text = f"{color} hair"
    else:
        text = "hair"
    style_text = HAIR_STYLE_NATURAL.get(style, "")
    if style_text:
        if style_text in ("straight", "wavy", "curly", "large curls"):
            text = f"{style_text} {text}"
        else:
            text = f"{text} {style_text}"
    if bangs:
        bangs_text = BANGS_NATURAL.get(bangs, bangs)
        text = f"{text} with {bangs_text}"
    if beautifully_styled:
        text = f"{text}, beautifully styled"
    if text == "hair" and not beautifully_styled:
        return ""
    return text


def _breast_phrase(breast_size: str) -> str:
    key = _as_text(breast_size).lower()
    if not key or key in (NONE, PASSTHROUGH) or _is_passthrough(key):
        return ""
    return BREAST_NATURAL.get(key, f"{key} breasts")


def yaml_trait_fields_passthrough(data: dict[str, Any]) -> bool:
    """Return True when every trait in flat YAML is passthrough (or absent)."""
    if not isinstance(data, dict) or not data:
        return True
    checks = (
        data.get("eyes"),
        data.get("skin"),
        data.get("hair_color"),
        data.get("hair_length"),
        data.get("hair_style"),
        data.get("bangs"),
        data.get("breast_size"),
    )
    return all(_is_passthrough(value) for value in checks)


def _all_hair_yaml_passthrough(data: dict[str, Any]) -> bool:
    if not isinstance(data, dict):
        return True
    hair_keys = ("hair_color", "hair_length", "hair_style", "bangs")
    return all(_is_passthrough(data.get(key)) for key in hair_keys)


def assemble_face_description(data: dict[str, Any] | None) -> str:
    """Eyes and skin only — for face detailer prompts (no hair or body)."""
    if not isinstance(data, dict):
        return ""
    face_bits: list[str] = []
    eyes = _eyes_phrase(_as_text(data.get("eyes")))
    skin = _skin_phrase(_as_text(data.get("skin")))
    if eyes:
        face_bits.append(eyes)
    if skin:
        face_bits.append(skin)
    if not face_bits:
        return ""
    return " and ".join(face_bits).capitalize() + "."


def assemble_character_description(data: dict[str, Any] | None) -> str:
    """Turn flat trait keys into model-agnostic natural-language appearance text."""
    if not isinstance(data, dict):
        return ""
    sentences: list[str] = []
    face = assemble_face_description(data).rstrip(".")
    if face:
        sentences.append(face)
    hair = _hair_phrase(data)
    if hair:
        sentences.append(hair.capitalize())
    bust = _breast_phrase(_as_text(data.get("breast_size")))
    if bust:
        sentences.append(bust.capitalize())
    return _join_natural(*sentences)


def assemble_face_from_yaml(text: str) -> str:
    """Parse trait YAML and return face-only natural-language text."""
    return assemble_face_description(parse_character_yaml(text))


def assemble_character_from_yaml(text: str) -> str:
    """Parse YAML and return natural-language appearance text."""
    return assemble_character_description(parse_character_yaml(text))