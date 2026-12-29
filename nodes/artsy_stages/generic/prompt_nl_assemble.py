"""Assemble natural-language prompt parts and fill a base prompt card."""

from __future__ import annotations

from typing import Any

from ..shared.prompt_nl_assemble import (
    build_face_natural_language_prompt,
    build_natural_language_prompt_parts,
)
from .prompts import (
    _card_prompt,
    empty_prompt_parts,
    fill_base_prompt,
    format_prompt_parts,
    merge_prompt_parts,
)
from .scene_cards import style_prompt_card_text


class AssembleNaturalLanguageCharacterPrompt:
    """Merge NL traits, outfit, and scene parts into image and face prompts."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "base_prompt_card": ("BASE_PROMPT_CARD",),
                "character_yaml": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": False,
                        "tooltip": "Flat YAML from Build Character Traits.",
                    },
                ),
                "pose": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": False,
                        "tooltip": "From Resolve Scene (Natural Language).",
                    },
                ),
                "perspective": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": False,
                        "tooltip": "From Resolve Scene (Natural Language).",
                    },
                ),
                "expression": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": False,
                        "tooltip": "From Resolve Scene (Natural Language).",
                    },
                ),
            },
            "optional": {
                "clothing": (
                    "CLOTHING_CARD",
                    {"tooltip": "Clothing from Assemble Outfit (Natural Language) or a clothing card."},
                ),
                "style_prompt_card": ("STYLE_PROMPT_CARD",),
                "style_prompt_override": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": False,
                        "tooltip": "Replaces the style prompt card phrase when non-empty.",
                    },
                ),
                "extra": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": True,
                        "tooltip": "Free-form detail appended on the image prompt only.",
                    },
                ),
            },
        }

    RETURN_TYPES = ("STRING", "STRING", "PROMPT_PARTS", "STRING", "STRING")
    RETURN_NAMES = ("prompt", "face_prompt", "parts", "image_missing", "preview")
    FUNCTION = "assemble"
    CATEGORY = "ArtsyStages/Prompts"

    def assemble(
        self,
        base_prompt_card: dict[str, Any],
        character_yaml: str,
        pose: str,
        perspective: str,
        expression: str,
        clothing: dict[str, Any] | None = None,
        style_prompt_card: dict[str, Any] | None = None,
        style_prompt_override: str = "",
        extra: str = "",
    ) -> tuple[str, str, dict[str, str], str, str]:
        override = style_prompt_override.strip()
        style = override if override else style_prompt_card_text(style_prompt_card)
        built = build_natural_language_prompt_parts(
            character_yaml=character_yaml,
            clothing_card=clothing,
            pose=pose,
            perspective=perspective,
            expression=expression,
            style_prompt=style,
            extra=extra,
        )
        parts = merge_prompt_parts(empty_prompt_parts(), built)
        image_template = _card_prompt(base_prompt_card, "Image")
        prompt, image_missing = fill_base_prompt(image_template, parts)
        face_prompt = build_face_natural_language_prompt(
            character_yaml=character_yaml,
            expression=expression,
            style_prompt=style,
        )
        return (prompt, face_prompt, parts, ", ".join(image_missing), format_prompt_parts(parts))


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_AssembleNaturalLanguageCharacterPrompt": AssembleNaturalLanguageCharacterPrompt,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_AssembleNaturalLanguageCharacterPrompt": "Assemble Character Prompt (Natural Language)",
}