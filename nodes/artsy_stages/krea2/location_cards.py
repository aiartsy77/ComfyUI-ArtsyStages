"""Krea 2 location card selection (prompt + optional background LoRA)."""

from __future__ import annotations

from typing import Any

from ..generic.loras import empty_lora_stack
from ..illustrious.location_cards import (
    PICK_CHOICES,
    _as_location_list,
    _as_text,
    empty_location_card,
    load_location_card,
    location_card_lora_stack,
    pick_location,
    resolve_location_card_path,
)

KREA2_LOCATION_PROFILE = "krea2"
NONE_LOCATION_CHOICE = "None"


def is_none_location_choice(value: Any) -> bool:
    """Return True when a Krea 2 location picker value means no card."""
    text = _as_text(value)
    return not text or text.casefold() == NONE_LOCATION_CHOICE.casefold()


def none_location_card() -> dict[str, Any]:
    """Return an empty location card used when no Krea 2 location is selected."""
    card = empty_location_card()
    card["id"] = "none"
    card["name"] = NONE_LOCATION_CHOICE
    card["locations"] = []
    return card


class SelectKrea2Location:
    """Pick a location prompt and optional background LoRA from a Krea 2 location card."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "card": (
                    "STRING",
                    {
                        "default": NONE_LOCATION_CHOICE,
                        "multiline": False,
                        "tooltip": "Krea 2 location card, or None for no location.",
                    },
                ),
                "pick": (
                    list(PICK_CHOICES),
                    {
                        "default": "first",
                        "tooltip": "How to choose one location prompt from the card list.",
                    },
                ),
                "seed": (
                    "INT",
                    {
                        "default": 0,
                        "min": 0,
                        "max": 0xFFFFFFFFFFFFFFFF,
                        "tooltip": "Seed used when pick is random.",
                    },
                ),
                "index": (
                    "INT",
                    {
                        "default": 0,
                        "min": 0,
                        "max": 9999,
                        "tooltip": "Zero-based location index used when pick is index.",
                    },
                ),
                "location": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": False,
                        "tooltip": "Optional override. When set, replaces the picked list item.",
                    },
                ),
            },
        }

    RETURN_TYPES = ("LOCATION_CARD", "STRING", "LORA_STACK")
    RETURN_NAMES = ("location_card", "location", "location_loras")
    FUNCTION = "select"
    CATEGORY = "ArtsyStages/Cards"

    def select(
        self,
        card: str,
        pick: str = "first",
        seed: int = 0,
        index: int = 0,
        location: str = "",
    ) -> tuple[dict[str, Any], str, dict[str, Any]]:
        profile = KREA2_LOCATION_PROFILE
        if is_none_location_choice(card):
            chosen = pick_location([], pick=pick, seed=seed, index=index, override=location)
            return (none_location_card(), chosen, empty_lora_stack())
        location_card = load_location_card(card, profile=profile)
        choices = _as_location_list(location_card.get("locations"))
        chosen = pick_location(choices, pick=pick, seed=seed, index=index, override=location)
        stack = location_card_lora_stack(location_card)
        return (location_card, chosen, stack)

    @classmethod
    def IS_CHANGED(
        cls,
        card: str,
        pick: str = "first",
        seed: int = 0,
        index: int = 0,
        location: str = "",
    ) -> str:
        try:
            mtime = (
                0.0
                if is_none_location_choice(card)
                else resolve_location_card_path(card, profile=KREA2_LOCATION_PROFILE).stat().st_mtime
            )
        except (OSError, ValueError):
            mtime = 0.0
        return f"{mtime}:{_as_text(pick)}:{int(seed)}:{int(index)}:{_as_text(location)}"

    @classmethod
    def VALIDATE_INPUTS(
        cls,
        card: str,
        pick: str = "first",
        seed: int = 0,
        index: int = 0,
        location: str = "",
    ) -> bool | str:
        try:
            if _as_text(pick).lower() not in PICK_CHOICES:
                return f"Unknown location pick mode: {pick}"
            if is_none_location_choice(card):
                return True
            resolve_location_card_path(card, profile=KREA2_LOCATION_PROFILE)
        except (OSError, ValueError) as exc:
            return str(exc)
        return True


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_SelectKrea2Location": SelectKrea2Location,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_SelectKrea2Location": "Select Krea 2 Location",
}