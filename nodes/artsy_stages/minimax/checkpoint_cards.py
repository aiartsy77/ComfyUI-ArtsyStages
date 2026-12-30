"""MiniMax H3 Image checkpoint card selection."""

from __future__ import annotations

from typing import Any

from ..krea2.checkpoint_cards import SelectCheckpointCard, load_checkpoint_card, resolve_checkpoint_card_path

MINIMAX_H3_CHECKPOINT_FAMILY = "minimax_h3_image"


class SelectMinimaxH3ImageCheckpointCard:
    """Pick a MiniMax H3 Image checkpoint card from cards/minimax_h3_image/checkpoints."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "card": ("STRING", {"default": "", "multiline": False}),
            },
        }

    RETURN_TYPES = ("CHECKPOINT_CARD", "STRING")
    RETURN_NAMES = ("card", "summary")
    FUNCTION = "select"
    CATEGORY = "ArtsyStages/Cards"

    def select(self, card: str = "") -> tuple[dict[str, Any], str]:
        return SelectCheckpointCard().select(family=MINIMAX_H3_CHECKPOINT_FAMILY, card=card)

    @classmethod
    def IS_CHANGED(cls, card: str = "") -> float:
        return SelectCheckpointCard.IS_CHANGED(family=MINIMAX_H3_CHECKPOINT_FAMILY, card=card)

    @classmethod
    def VALIDATE_INPUTS(cls, card: str = "") -> bool | str:
        try:
            resolve_checkpoint_card_path(card, family=MINIMAX_H3_CHECKPOINT_FAMILY)
        except (OSError, ValueError) as exc:
            return str(exc)
        if card:
            loaded = load_checkpoint_card(card, family=MINIMAX_H3_CHECKPOINT_FAMILY)
            card_family = loaded.get("family")
            if card_family and card_family != MINIMAX_H3_CHECKPOINT_FAMILY:
                return f"Checkpoint card family is {card_family}, expected {MINIMAX_H3_CHECKPOINT_FAMILY}."
        return True


NODE_CLASS_MAPPINGS = {
    "ArtsyStages_SelectMinimaxH3ImageCheckpointCard": SelectMinimaxH3ImageCheckpointCard,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "ArtsyStages_SelectMinimaxH3ImageCheckpointCard": "Select MiniMax H3 Image Checkpoint Card",
}