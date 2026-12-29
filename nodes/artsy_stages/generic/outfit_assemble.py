"""Assemble Build Outfit YAML into natural-language clothing slots (Krea 2 and similar)."""

from __future__ import annotations

from typing import Any

from ..illustrious.clothing_cards import empty_clothing_card
from ..shared.outfit_assemble import assemble_clothing_from_yaml


def clothing_card_from_outfit_yaml(outfit_yaml: str) -> dict[str, Any]:
    """Build a CLOTHING_CARD mapping from Build Outfit YAML."""
    card = empty_clothing_card()
    slots = assemble_clothing_from_yaml(outfit_yaml, style="natural")
    card["id"] = "built_outfit"
    card["name"] = "Built Outfit"
    card["clothing"]["upper_body"] = slots["upper_body"]
    card["clothing"]["lower_body"] = slots["lower_body"]
    card["clothing"]["extra_front"] = slots["extra_front"]
    card["clothing"]["extra_rear"] = slots["extra_rear"]
    card["clothing"]["footwear"] = slots["footwear"]
    card["clothing"]["lora"] = slots.get("lora", "")
    return card


class AssembleOutfitClothing:
    """Turn Build Outfit YAML into natural-language clothing prompt parts."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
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

    RETURN_TYPES = ("CLOTHING_CARD",)
    RETURN_NAMES = ("clothing",)
    FUNCTION = "assemble"
    CATEGORY = "ArtsyStages/Scene"

    def assemble(self, outfit_yaml: str = "") -> tuple[dict[str, Any]]:
        return (clothing_card_from_outfit_yaml(outfit_yaml),)

    @classmethod
    def IS_CHANGED(cls, outfit_yaml: str = "") -> str:
        return outfit_yaml


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_AssembleOutfitClothing": AssembleOutfitClothing,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_AssembleOutfitClothing": "Assemble Outfit (Natural Language)",
}