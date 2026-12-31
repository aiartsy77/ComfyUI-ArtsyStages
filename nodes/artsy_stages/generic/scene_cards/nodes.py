"""ComfyUI Load * Card nodes."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .cards import load_scene_card
from .paths import resolve_scene_card_path
from .registry import card_type_info
from .util import as_text

def make_load_node(card_type: str) -> type:
    """Create a Load * Card node class for one scene card type."""
    info = card_type_info(card_type)
    output_type = info["output_type"]
    emit_id = card_type in {"krea2_style_prompt", "minimax_h3_image_style_prompt"}

    class LoadSceneCard:
        """ComfyUI node that loads a YAML scene card into a dictionary."""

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
                },
            }

        RETURN_TYPES = (output_type, "STRING") if emit_id else (output_type,)
        RETURN_NAMES = ("card", "id") if emit_id else ("card",)
        FUNCTION = "load"
        CATEGORY = "ArtsyStages/Cards"

        def load(self, card: str) -> tuple[Any, ...]:
            loaded = load_scene_card(card_type, card)
            if emit_id:
                return (loaded, as_text(loaded.get("id")) or Path(card).stem)
            return (loaded,)

        @classmethod
        def IS_CHANGED(cls, card: str) -> float:
            try:
                return resolve_scene_card_path(card_type, card).stat().st_mtime
            except (OSError, ValueError):
                return 0.0

        @classmethod
        def VALIDATE_INPUTS(cls, card: str) -> bool | str:
            try:
                resolve_scene_card_path(card_type, card)
            except (OSError, ValueError) as exc:
                return str(exc)
            return True

    LoadSceneCard.__name__ = info["node_class"]
    LoadSceneCard.__qualname__ = info["node_class"]
    return LoadSceneCard


def empty_style_prompt_card() -> dict[str, Any]:
    """Return an empty style prompt card."""
    return empty_scene_card("style_prompt")


def style_prompt_card_text(card: dict[str, Any] | None) -> str:
    """Return the prompt phrase stored on a style prompt card."""
    if not isinstance(card, dict):
        return ""
    return as_text(card.get("prompt"))


def load_style_prompt_card_choice(value: str) -> dict[str, Any]:
    """Load a style prompt card, or return an empty card when no path is set."""
    if not as_text(value):
        return empty_style_prompt_card()
    return load_scene_card("style_prompt", value)


def extra_card_text(card: dict[str, Any] | None) -> str:
    """Return the extra snippet stored on an extra card."""
    if not isinstance(card, dict):
        return ""
    return as_text(card.get("prompt"))


LoadPerspectiveCard = make_load_node("perspective")
LoadExpressionCard = make_load_node("expression")
LoadPoseCard = make_load_node("pose")
LoadBasePromptCard = make_load_node("base_prompt")
LoadStylePromptCard = make_load_node("style_prompt")
LoadKrea2BasePromptCard = make_load_node("krea2_base_prompt")
LoadKrea2StylePromptCard = make_load_node("krea2_style_prompt")
LoadMinimaxH3ImageBasePromptCard = make_load_node("minimax_h3_image_base_prompt")
LoadMinimaxH3ImageStylePromptCard = make_load_node("minimax_h3_image_style_prompt")
LoadGenericPerspectiveCard = make_load_node("generic_perspective")
LoadGenericExpressionCard = make_load_node("generic_expression")
LoadGenericPoseCard = make_load_node("generic_pose")

NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_LoadPerspectiveCard": LoadPerspectiveCard,
    "ArtsyStages_LoadExpressionCard": LoadExpressionCard,
    "ArtsyStages_LoadPoseCard": LoadPoseCard,
    "ArtsyStages_LoadBasePromptCard": LoadBasePromptCard,
    "ArtsyStages_LoadStylePromptCard": LoadStylePromptCard,
    "ArtsyStages_LoadKrea2BasePromptCard": LoadKrea2BasePromptCard,
    "ArtsyStages_LoadKrea2StylePromptCard": LoadKrea2StylePromptCard,
    "ArtsyStages_LoadMinimaxH3ImageBasePromptCard": LoadMinimaxH3ImageBasePromptCard,
    "ArtsyStages_LoadMinimaxH3ImageStylePromptCard": LoadMinimaxH3ImageStylePromptCard,
    "ArtsyStages_LoadGenericPerspectiveCard": LoadGenericPerspectiveCard,
    "ArtsyStages_LoadGenericExpressionCard": LoadGenericExpressionCard,
    "ArtsyStages_LoadGenericPoseCard": LoadGenericPoseCard,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_LoadPerspectiveCard": "Load Perspective Card",
    "ArtsyStages_LoadExpressionCard": "Load Expression Card",
    "ArtsyStages_LoadPoseCard": "Load Pose Card",
    "ArtsyStages_LoadBasePromptCard": "Load Base Prompt Card",
    "ArtsyStages_LoadStylePromptCard": "Load Style Prompt Card",
    "ArtsyStages_LoadKrea2BasePromptCard": "Load Krea 2 Base Prompt Card",
    "ArtsyStages_LoadKrea2StylePromptCard": "Load Krea 2 Style Prompt Card",
    "ArtsyStages_LoadMinimaxH3ImageBasePromptCard": "Load MiniMax H3 Image Base Prompt Card",
    "ArtsyStages_LoadMinimaxH3ImageStylePromptCard": "Load MiniMax H3 Image Style Prompt Card",
    "ArtsyStages_LoadGenericPerspectiveCard": "Load Generic Perspective Card",
    "ArtsyStages_LoadGenericExpressionCard": "Load Generic Expression Card",
    "ArtsyStages_LoadGenericPoseCard": "Load Generic Pose Card",
}
