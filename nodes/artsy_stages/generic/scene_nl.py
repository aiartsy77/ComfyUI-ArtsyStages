"""Compose and resolve natural-language scene cards (pose, perspective, expression)."""

from __future__ import annotations

import random
from typing import Any

from ..generic.scene_cards import find_scene_card_by_id, scene_cards_mtime_token
from ..illustrious.scene import (
    format_combo,
    make_selection,
    parse_combo,
    selection_from_inputs,
)
from ..shared.character_assemble import _join_natural

GENERIC_CARD_TYPES = {
    "pose": "generic_pose",
    "perspective": "generic_perspective",
    "expression": "generic_expression",
}


def _as_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _resolve_group_or_card(card_type: str, requested_id: str, rng: random.Random) -> tuple[dict[str, Any], str]:
    """Load a card, expanding a group to one member with the given RNG."""
    requested = find_scene_card_by_id(card_type, requested_id)
    if requested.get("kind") != "group":
        return requested, requested_id
    members = [member for member in requested.get("members") or [] if _as_text(member)]
    if not members:
        raise ValueError(f"{card_type.capitalize()} group '{requested_id}' has no members.")
    chosen_id = rng.choice(members)
    chosen = find_scene_card_by_id(card_type, chosen_id)
    if chosen.get("kind") == "group":
        raise ValueError(f"Nested groups are not allowed: {chosen_id}")
    return chosen, chosen_id


def resolve_natural_scene_selection(selection: dict[str, str], seed: int) -> dict[str, Any]:
    """Resolve generic scene cards and build natural-language prompt parts."""
    rng = random.Random(int(seed))
    pose_card, pose_id = _resolve_group_or_card(GENERIC_CARD_TYPES["pose"], selection["pose"], rng)
    perspective_card, perspective_id = _resolve_group_or_card(
        GENERIC_CARD_TYPES["perspective"],
        selection["perspective"],
        rng,
    )
    expression_card, expression_id = _resolve_group_or_card(
        GENERIC_CARD_TYPES["expression"],
        selection["expression"],
        rng,
    )
    pose_prompt = _as_text(pose_card.get("prompt"))
    perspective_prompt = _as_text(perspective_card.get("prompt"))
    expression_prompt = _as_text(expression_card.get("prompt"))
    extra = _as_text(selection.get("extra"))
    description = _join_natural(pose_prompt, perspective_prompt, expression_prompt, extra)
    requested_combo = selection.get("combo") or format_combo(
        selection["pose"],
        selection["perspective"],
        selection["expression"],
        extra,
    )
    resolved_combo = format_combo(pose_id, perspective_id, expression_id, extra)
    return {
        "combo": requested_combo,
        "resolved_combo": resolved_combo,
        "seed": int(seed),
        "requested_pose_id": selection["pose"],
        "requested_perspective_id": selection["perspective"],
        "requested_expression_id": selection["expression"],
        "pose_id": pose_id,
        "perspective_id": perspective_id,
        "expression_id": expression_id,
        "prompts": {
            "pose": pose_prompt,
            "perspective": perspective_prompt,
            "expression": expression_prompt,
            "extra": extra,
            "description": description,
        },
        "cards": {
            "pose": {key: value for key, value in pose_card.items() if key != "_path"},
            "perspective": {key: value for key, value in perspective_card.items() if key != "_path"},
            "expression": {key: value for key, value in expression_card.items() if key != "_path"},
        },
    }


class ComposeNaturalScene:
    """Pick generic pose, perspective, and expression cards into a structured selection."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "pose": ("STRING", {"default": "", "multiline": False}),
                "perspective": ("STRING", {"default": "", "multiline": False}),
                "expression": ("STRING", {"default": "", "multiline": False}),
                "extra": ("STRING", {"default": "", "multiline": False}),
            },
        }

    RETURN_TYPES = ("SCENE_SELECTION", "STRING")
    RETURN_NAMES = ("selection", "combo")
    FUNCTION = "compose"
    CATEGORY = "ArtsyStages/Scene"

    def compose(self, pose: str, perspective: str, expression: str, extra: str = "") -> tuple[dict[str, str], str]:
        selection = make_selection(pose, perspective, expression, extra)
        if not selection["pose"] or not selection["perspective"] or not selection["expression"]:
            raise ValueError("Select a pose, perspective, and expression.")
        return (selection, selection["combo"])


class ResolveNaturalScene:
    """Resolve a natural-language scene selection into appearance and camera text."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "seed": ("INT", {"default": 0, "min": 0, "max": 0xFFFFFFFFFFFFFFFF}),
            },
            "optional": {
                "selection": ("SCENE_SELECTION",),
                "combo": ("STRING", {"default": "", "multiline": False}),
            },
        }

    RETURN_TYPES = ("STRING", "STRING", "STRING", "STRING", "STRING")
    RETURN_NAMES = ("description", "pose", "perspective", "expression", "combo")
    FUNCTION = "resolve"
    CATEGORY = "ArtsyStages/Scene"

    def resolve(
        self,
        seed: int,
        selection: dict[str, Any] | None = None,
        combo: str = "",
    ) -> tuple[str, str, str, str, str]:
        requested = selection_from_inputs(selection, combo)
        scene = resolve_natural_scene_selection(requested, seed)
        prompts = scene["prompts"]
        return (
            prompts["description"],
            prompts["pose"],
            prompts["perspective"],
            prompts["expression"],
            scene["combo"],
        )

    @classmethod
    def IS_CHANGED(
        cls,
        seed: int,
        selection: dict[str, Any] | None = None,
        combo: str = "",
    ) -> str:
        requested = ""
        try:
            requested = str(selection_from_inputs(selection, combo))
        except ValueError:
            requested = f"{selection}|{combo}"
        return f"{seed}|{requested}|{scene_cards_mtime_token()}"


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_ComposeNaturalScene": ComposeNaturalScene,
    "ArtsyStages_ResolveNaturalScene": ResolveNaturalScene,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_ComposeNaturalScene": "Compose Scene (Natural Language)",
    "ArtsyStages_ResolveNaturalScene": "Resolve Scene (Natural Language)",
}