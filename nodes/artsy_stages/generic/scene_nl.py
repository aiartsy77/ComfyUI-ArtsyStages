"""Compose and resolve natural-language scene cards (pose, perspective, expression)."""

from __future__ import annotations

import random
from typing import Any

from ..generic.scene_cards import find_scene_card_by_id, scene_cards_mtime_token
from ..illustrious.scene import (
    ComposeScene,
    _resolve_group_or_card,
    format_combo,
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


class ComposeNaturalScene(ComposeScene):
    """Same as Compose Scene, but card pickers load from cards/generic/{poses,perspectives,expressions}."""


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