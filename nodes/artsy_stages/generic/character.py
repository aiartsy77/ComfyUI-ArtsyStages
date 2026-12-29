"""Build Character Traits node: flat YAML catalog keys for non-Illustrious workflows."""

from __future__ import annotations

from typing import Any

import yaml

from ..illustrious.character_traits import (
    BREAST_SIZES,
    EYE_COLORS,
    HAIR_BANGS,
    HAIR_COLORS,
    HAIR_LENGTHS,
    HAIR_STYLES,
    NONE,
    PASSTHROUGH,
    SKIN_OPTIONS,
)

SKIN_CHOICES = tuple(SKIN_OPTIONS.keys())
HAIR_STYLE_CHOICES = tuple(HAIR_STYLES.keys())
HAIR_LENGTH_CHOICES = (*HAIR_LENGTHS, NONE)
HAIR_BANGS_CHOICES = (NONE, *HAIR_BANGS)
EYE_CHOICES = (PASSTHROUGH, *EYE_COLORS)
SKIN_DROPDOWN = (PASSTHROUGH, *SKIN_CHOICES)
HAIR_COLOR_CHOICES = (PASSTHROUGH, *HAIR_COLORS)
HAIR_LENGTH_DROPDOWN = (PASSTHROUGH, *HAIR_LENGTH_CHOICES)
HAIR_STYLE_DROPDOWN = (PASSTHROUGH, *HAIR_STYLE_CHOICES)
HAIR_BANGS_DROPDOWN = (PASSTHROUGH, *HAIR_BANGS_CHOICES)
BREAST_DROPDOWN = (PASSTHROUGH, *BREAST_SIZES)


def _as_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _choice(value: Any, allowed: tuple[str, ...], default: str = PASSTHROUGH) -> str:
    text = _as_text(value).lower()
    if text in {item.lower() for item in allowed}:
        return text
    return default


def serialize_character_traits(values: dict[str, Any]) -> dict[str, Any]:
    """Map widget values to a flat trait dict (catalog keys only)."""
    return {
        "eyes": _choice(values.get("eyes"), EYE_CHOICES, PASSTHROUGH),
        "skin": _choice(values.get("skin"), SKIN_DROPDOWN, PASSTHROUGH),
        "hair_color": _choice(values.get("hair_color"), HAIR_COLOR_CHOICES, PASSTHROUGH),
        "hair_length": _choice(values.get("hair_length"), HAIR_LENGTH_DROPDOWN, PASSTHROUGH),
        "hair_style": _choice(values.get("hair_style"), HAIR_STYLE_DROPDOWN, PASSTHROUGH),
        "bangs": _choice(values.get("bangs"), HAIR_BANGS_DROPDOWN, PASSTHROUGH),
        "beautifully_styled": bool(values.get("beautifully_styled")),
        "breast_size": _choice(values.get("breast_size"), BREAST_DROPDOWN, PASSTHROUGH),
    }


def character_yaml_from_values(values: dict[str, Any]) -> str:
    """Return flat YAML for the current widget state."""
    payload = serialize_character_traits(values)
    return yaml.dump(payload, sort_keys=False, allow_unicode=True).strip()


class BuildCharacterTraits:
    """Compose flat character trait YAML from catalog dropdowns."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "eyes": (
                    list(EYE_CHOICES),
                    {"default": PASSTHROUGH, "tooltip": "Passthrough keeps the selected character card value."},
                ),
                "skin": (list(SKIN_DROPDOWN), {"default": PASSTHROUGH}),
                "hair_color": (list(HAIR_COLOR_CHOICES), {"default": PASSTHROUGH}),
                "hair_length": (list(HAIR_LENGTH_DROPDOWN), {"default": PASSTHROUGH}),
                "hair_style": (list(HAIR_STYLE_DROPDOWN), {"default": PASSTHROUGH}),
                "bangs": (list(HAIR_BANGS_DROPDOWN), {"default": PASSTHROUGH}),
                "beautifully_styled": (
                    "BOOLEAN",
                    {"default": False, "tooltip": "When enabled, describe overridden hair as beautifully styled."},
                ),
                "breast_size": (list(BREAST_DROPDOWN), {"default": PASSTHROUGH}),
            },
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("yaml",)
    FUNCTION = "build"
    CATEGORY = "ArtsyStages/Scene"

    def build(self, **kwargs: Any) -> tuple[str]:
        return (character_yaml_from_values(kwargs),)

    @classmethod
    def IS_CHANGED(cls, **kwargs: Any) -> str:
        return character_yaml_from_values(kwargs)


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_BuildCharacterTraits": BuildCharacterTraits,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_BuildCharacterTraits": "Build Character Traits",
}