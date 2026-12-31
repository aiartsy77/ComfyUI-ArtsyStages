"""Assemble natural-language prompt parts and fill a base prompt card."""

from __future__ import annotations

from typing import Any

from ..illustrious.location_cards import _as_location_list, location_card_lora_stack, pick_location
from ..shared.prompt_nl_assemble import (
    build_face_natural_language_prompt,
    build_natural_language_prompt_parts,
    character_card_lora_stack,
)
from .loras import (
    add_lora_tags_only,
    append_prompt_line,
    empty_lora_stack,
    lora_stack_style_trigger_text,
    merge_lora_stacks,
    prepend_prompt_line,
    strip_lora_tags,
    style_trigger_placement_on_stack,
)
from .prompts import (
    _as_text,
    _card_prompt,
    _join_prompt,
    empty_prompt_parts,
    fill_base_prompt,
    format_prompt_parts,
    merge_prompt_parts,
)
from .scene_cards import style_prompt_card_text


def apply_style_lora_trigger_placement(
    parts: dict[str, str],
    style_loras: dict[str, Any] | None,
) -> tuple[dict[str, str], str, str]:
    """Merge style LoRA triggers into prompt parts when style_loras carries placement metadata."""
    placement = style_trigger_placement_on_stack(style_loras)
    if not placement:
        return parts, "", ""
    triggers = lora_stack_style_trigger_text(style_loras)
    if not triggers:
        return parts, placement, ""
    updated = dict(parts)
    if placement == "prepend style prompt":
        updated["style_prompt"] = _join_prompt(triggers, parts.get("style_prompt", ""))
    elif placement == "append style prompt":
        updated["style_prompt"] = _join_prompt(parts.get("style_prompt", ""), triggers)
    return updated, placement, triggers


def finalize_prompt_with_style_triggers(prompt: str, placement: str, triggers: str) -> str:
    if not triggers or placement not in ("prepend prompt", "append prompt"):
        return prompt
    if placement == "prepend prompt":
        return prepend_prompt_line(prompt, triggers)
    return append_prompt_line(prompt, triggers)


class AssembleNaturalLanguageCharacterPrompt:
    """Merge NL traits, outfit, and scene parts into image and face prompts."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "base_prompt_card": ("BASE_PROMPT_CARD",),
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
                        "tooltip": "From Resolve Scene (Natural Language). Full-body shots keep footwear in the clothing text; cowboy shots, close-ups, portraits, waist-up, and medium shots omit it.",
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
                "character_card": (
                    "CHARACTER_CARD",
                    {"tooltip": "Krea 2, MiniMax H3, or Illustrious character card. Trait YAML and clothing inputs override card fields when connected."},
                ),
                "character_yaml": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": False,
                        "tooltip": "Optional flat YAML from Build Character Traits. Non-passthrough traits override the character card; passthrough keeps each field from the card.",
                    },
                ),
                "clothing": (
                    "CLOTHING_CARD",
                    {"tooltip": "Clothing from Assemble Outfit (Natural Language) or a clothing card. When connected, overrides clothing on the character card."},
                ),
                "location_card": (
                    "LOCATION_CARD",
                    {"tooltip": "Optional location card (e.g. from Select Krea 2 Location). None or an empty card adds no location prompt or LoRA."},
                ),
                "location": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": False,
                        "tooltip": "Location prompt text. When empty, uses the first entry on the location card.",
                    },
                ),
                "style_loras": (
                    "LORA_STACK",
                    {"tooltip": "Style LoRAs from Select Illustrious Style LoRAs, Select Krea 2 Style LoRAs, or Select MiniMax H3 Image Style LoRAs."},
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
                        "tooltip": "Free-form detail appended on the image prompt; <lora:…> tags merge into the loras output for Apply LoRA Stack.",
                    },
                ),
            },
        }

    RETURN_TYPES = ("STRING", "STRING", "PROMPT_PARTS", "STRING", "STRING", "LORA_STACK")
    RETURN_NAMES = ("prompt", "face_prompt", "parts", "image_missing", "preview", "loras")
    FUNCTION = "assemble"
    CATEGORY = "ArtsyStages/Prompts"

    def assemble(
        self,
        base_prompt_card: dict[str, Any],
        pose: str,
        perspective: str,
        expression: str,
        character_card: dict[str, Any] | None = None,
        character_yaml: str = "",
        clothing: dict[str, Any] | None = None,
        location_card: dict[str, Any] | None = None,
        location: str = "",
        style_loras: dict[str, Any] | None = None,
        style_prompt_card: dict[str, Any] | None = None,
        style_prompt_override: str = "",
        extra: str = "",
    ) -> tuple[str, str, dict[str, str], str, str, dict[str, Any]]:
        location_text = self._resolve_location_text(location_card, location)
        override = style_prompt_override.strip()
        style = override if override else style_prompt_card_text(style_prompt_card)
        image_template = _card_prompt(base_prompt_card, "Image")
        built = build_natural_language_prompt_parts(
            character_yaml=character_yaml,
            character_card=character_card,
            clothing_card=clothing,
            pose=pose,
            perspective=perspective,
            expression=expression,
            location=location_text,
            style_prompt=style,
            extra=extra,
            perspective_in_extra="<perspective>" not in image_template,
        )
        parts = merge_prompt_parts(empty_prompt_parts(), built)
        parts, style_placement, style_triggers = apply_style_lora_trigger_placement(parts, style_loras)
        prompt, image_missing = fill_base_prompt(image_template, parts)
        prompt = finalize_prompt_with_style_triggers(prompt, style_placement, style_triggers)
        face_prompt = build_face_natural_language_prompt(
            character_yaml=character_yaml,
            character_card=character_card,
            expression=expression,
            style_prompt=parts.get("style_prompt", style),
        )
        extra_stack = empty_lora_stack()
        add_lora_tags_only(extra_stack, "extra", extra)
        loras = merge_lora_stacks(
            character_card_lora_stack(character_card),
            location_card_lora_stack(location_card),
            style_loras if style_loras is not None else empty_lora_stack(),
            extra_stack,
        )
        return (prompt, face_prompt, parts, ", ".join(image_missing), format_prompt_parts(parts), loras)

    @staticmethod
    def _resolve_location_text(
        location_card: dict[str, Any] | None,
        location: str,
    ) -> str:
        override = _as_text(location)
        if override:
            return strip_lora_tags(override)
        if not isinstance(location_card, dict):
            return ""
        choices = _as_location_list(location_card.get("locations"))
        return strip_lora_tags(pick_location(choices, pick="first", seed=0, index=0, override=""))


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_AssembleNaturalLanguageCharacterPrompt": AssembleNaturalLanguageCharacterPrompt,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_AssembleNaturalLanguageCharacterPrompt": "Assemble Character Prompt (Natural Language)",
}