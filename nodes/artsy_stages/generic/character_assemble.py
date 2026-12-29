"""Assemble flat character trait YAML into natural-language appearance text."""

from __future__ import annotations

from typing import Any

from ..shared.character_assemble import assemble_character_from_yaml


class AssembleCharacterTraits:
    """Turn Build Character Traits YAML into natural-language appearance text."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "character_yaml": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": True,
                        "tooltip": "Flat YAML from Build Character Traits.",
                    },
                ),
            },
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("description",)
    FUNCTION = "assemble"
    CATEGORY = "ArtsyStages/Scene"

    def assemble(self, character_yaml: str = "") -> tuple[str]:
        return (assemble_character_from_yaml(character_yaml),)

    @classmethod
    def IS_CHANGED(cls, character_yaml: str = "") -> str:
        return character_yaml


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_AssembleCharacterTraits": AssembleCharacterTraits,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_AssembleCharacterTraits": "Assemble Character (Natural Language)",
}