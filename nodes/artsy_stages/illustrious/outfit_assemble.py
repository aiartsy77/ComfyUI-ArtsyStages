"""Apply Build Outfit YAML to an Illustrious character card (danbooru clothing slots)."""

from __future__ import annotations

import copy
from typing import Any

from .cards import empty_character_card
from .clothing_cards import _join_prompt
from ..shared.outfit_assemble import assemble_clothing_from_yaml


def apply_built_outfit_to_character(
    character_card: dict[str, Any] | None,
    outfit_yaml: str,
) -> dict[str, Any]:
    """Merge assembled danbooru clothing slots into a character card."""
    result = copy.deepcopy(character_card) if isinstance(character_card, dict) else empty_character_card()
    clothing = result.get("clothing") if isinstance(result.get("clothing"), dict) else {}
    assembled = assemble_clothing_from_yaml(outfit_yaml, style="danbooru")
    replaced = {
        "upper_body": assembled["upper_body"],
        "lower_body": assembled["lower_body"],
        "footwear": assembled["footwear"],
        "extra_front": assembled["extra_front"],
        "extra_rear": assembled["extra_rear"],
        "lora": assembled.get("lora", ""),
    }
    for key, value in clothing.items():
        if key not in replaced:
            replaced[key] = copy.deepcopy(value)
    result["clothing"] = replaced
    return result


class ApplyBuiltOutfitToCharacter:
    """Pipe a character card through Build Outfit YAML → danbooru clothing slots."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "character_card": ("CHARACTER_CARD",),
                "outfit_yaml": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": True,
                        "tooltip": "YAML from Build Outfit.",
                    },
                ),
            },
        }

    RETURN_TYPES = ("CHARACTER_CARD",)
    RETURN_NAMES = ("card",)
    FUNCTION = "apply"
    CATEGORY = "ArtsyStages/Cards"

    def apply(self, character_card: dict[str, Any], outfit_yaml: str = "") -> tuple[dict[str, Any]]:
        return (apply_built_outfit_to_character(character_card, outfit_yaml),)

    @classmethod
    def IS_CHANGED(cls, character_card: dict[str, Any], outfit_yaml: str = "") -> str:
        return _join_prompt(outfit_yaml, str(character_card.get("id", "")))


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_ApplyBuiltOutfitToCharacter": ApplyBuiltOutfitToCharacter,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_ApplyBuiltOutfitToCharacter": "Apply Built Outfit (Illustrious)",
}