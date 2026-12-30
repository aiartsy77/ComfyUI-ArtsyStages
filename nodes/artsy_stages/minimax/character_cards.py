"""MiniMax H3 Image character card selection."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from ..generic.loras import parse_lora_tags
from ..illustrious.cards import (
    apply_character_overrides,
    load_character_card,
    resolve_card_path,
)

_UNSAFE_SEGMENT = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')


def _sanitize_segment(value: str, fallback: str) -> str:
    """Return a Windows-safe path segment."""
    text = _UNSAFE_SEGMENT.sub("_", str(value or "").strip()).replace(" ", "_")
    text = re.sub(r"_+", "_", text).strip(" ._")
    return text or fallback


def _character_lora_stem(lora: str) -> str:
    """Return the first character LoRA filename stem."""
    tags = parse_lora_tags(lora or "")
    raw = str(tags[0]["name"] if tags else lora or "").strip().replace("\\", "/")
    if not raw:
        return "none"
    return _sanitize_segment(Path(raw).stem or raw, "none")


MINIMAX_H3_CHARACTER_PROFILE = "minimax_h3_image"


class SelectMinimaxH3ImageCharacter:
    """Load a MiniMax H3 Image YAML character card (natural-language traits + character LoRA)."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "card": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": False,
                    },
                ),
                "override_weight": (
                    "BOOLEAN",
                    {
                        "default": False,
                        "tooltip": "When enabled, replace the character card LoRA weight.",
                    },
                ),
                "weight": (
                    "FLOAT",
                    {
                        "default": 1.0,
                        "min": 0.0,
                        "max": 10.0,
                        "step": 0.05,
                        "tooltip": "Character LoRA weight used when override_weight is enabled.",
                    },
                ),
            },
        }

    RETURN_TYPES = ("CHARACTER_CARD", "STRING", "STRING")
    RETURN_NAMES = ("character_card", "character", "character_lora")
    FUNCTION = "select"
    CATEGORY = "ArtsyStages/Cards"

    def select(
        self,
        card: str,
        override_weight: bool = False,
        weight: float = 1.0,
    ) -> tuple[dict[str, Any], str, str]:
        if not (card or "").strip():
            raise ValueError("Select a MiniMax H3 character card.")
        loaded = apply_character_overrides(
            load_character_card(card, profile=MINIMAX_H3_CHARACTER_PROFILE),
            override_weight=override_weight,
            weight=weight,
        )
        character = _sanitize_segment(str(loaded.get("id") or loaded.get("name") or ""), "character")
        character_lora = _character_lora_stem(str(loaded.get("lora") or ""))
        return (loaded, character, character_lora)

    @classmethod
    def IS_CHANGED(
        cls,
        card: str,
        override_weight: bool = False,
        weight: float = 1.0,
    ) -> str:
        try:
            mtime = (
                resolve_card_path(card, profile=MINIMAX_H3_CHARACTER_PROFILE).stat().st_mtime
                if (card or "").strip()
                else 0.0
            )
        except (OSError, ValueError):
            mtime = 0.0
        return f"{mtime}:{bool(override_weight)}:{float(weight)}"

    @classmethod
    def VALIDATE_INPUTS(
        cls,
        card: str,
        override_weight: bool = False,
        weight: float = 1.0,
    ) -> bool | str:
        try:
            if not (card or "").strip():
                return "Select a MiniMax H3 character card."
            resolve_card_path(card, profile=MINIMAX_H3_CHARACTER_PROFILE)
        except (OSError, ValueError) as exc:
            return str(exc)
        return True


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_SelectMinimaxH3ImageCharacter": SelectMinimaxH3ImageCharacter,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_SelectMinimaxH3ImageCharacter": "Select MiniMax H3 Image Character",
}
