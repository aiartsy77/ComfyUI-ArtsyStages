"""Assemble natural-language prompt parts and fill a base prompt card."""

from __future__ import annotations

from typing import Any

from ..shared.prompt_nl_assemble import build_natural_language_prompt_parts
from .prompts import (
    _card_prompt,
    empty_prompt_parts,
    fill_base_prompt,
    format_prompt_parts,
    merge_prompt_parts,
)
from .scene_cards import style_prompt_card_text


class AssembleNaturalLanguagePrompt:
    """Merge NL character, outfit, and scene text, then fill a base prompt template."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "base_prompt_card": ("BASE_PROMPT_CARD",),
            },
            "optional": {
                "character_description": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": True,
                        "tooltip": "Appearance text from Assemble Character (Natural Language).",
                    },
                ),
                "clothing": (
                    "CLOTHING_CARD",
                    {"tooltip": "Clothing from Assemble Outfit (Natural Language) or a clothing card."},
                ),
                "scene_description": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": True,
                        "tooltip": "Combined pose/perspective/expression from Resolve Scene (Natural Language).",
                    },
                ),
                "pose": ("STRING", {"default": "", "multiline": True}),
                "perspective": ("STRING", {"default": "", "multiline": True}),
                "expression": ("STRING", {"default": "", "multiline": True}),
                "style_prompt_card": ("STYLE_PROMPT_CARD",),
                "style_prompt": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": True,
                        "tooltip": "Overrides the style prompt card when non-empty.",
                    },
                ),
                "extra": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": True,
                        "tooltip": "Free-form detail appended after character, clothing, and scene.",
                    },
                ),
                "merge_all_into_extra": (
                    "BOOLEAN",
                    {
                        "default": True,
                        "tooltip": (
                            "When true, <extra> receives character, clothing, scene, and free text "
                            "(Krea-style). When false, only scene + free text go in <extra>."
                        ),
                    },
                ),
            },
        }

    RETURN_TYPES = ("STRING", "PROMPT_PARTS", "STRING", "STRING")
    RETURN_NAMES = ("prompt", "parts", "missing", "preview")
    FUNCTION = "assemble"
    CATEGORY = "ArtsyStages/Prompts"

    def assemble(
        self,
        base_prompt_card: dict[str, Any],
        character_description: str = "",
        clothing: dict[str, Any] | None = None,
        scene_description: str = "",
        pose: str = "",
        perspective: str = "",
        expression: str = "",
        style_prompt_card: dict[str, Any] | None = None,
        style_prompt: str = "",
        extra: str = "",
        merge_all_into_extra: bool = True,
    ) -> tuple[str, dict[str, str], str, str]:
        style = style_prompt.strip() if style_prompt.strip() else style_prompt_card_text(style_prompt_card)
        built = build_natural_language_prompt_parts(
            character_description=character_description,
            clothing_card=clothing,
            scene_description=scene_description,
            pose=pose,
            perspective=perspective,
            expression=expression,
            style_prompt=style,
            extra=extra,
            merge_all_into_extra=bool(merge_all_into_extra),
        )
        parts = merge_prompt_parts(empty_prompt_parts(), built)
        template = _card_prompt(base_prompt_card, "Image")
        prompt, missing = fill_base_prompt(template, parts)
        return (prompt, parts, ", ".join(missing), format_prompt_parts(parts))


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_AssembleNaturalLanguagePrompt": AssembleNaturalLanguagePrompt,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_AssembleNaturalLanguagePrompt": "Assemble Prompt (Natural Language)",
}