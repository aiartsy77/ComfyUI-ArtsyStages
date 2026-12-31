"""Configured card directories and empty card factories."""

from __future__ import annotations

import copy
from typing import Any

from ...shared.config import (
    GENERIC_TEMPLATE_DIR,
    ILLUSTRIOUS_TEMPLATE_DIR,
    get_configured_dir,
    get_path_setting,
)
from .constants import (
    BASE_PROMPT_CARD_TYPES,
    BASE_PROMPT_TEMPLATE,
    CARD_TYPES,
    EXPRESSION_PROMPT_TEMPLATE,
    GENERIC_PERSPECTIVE_TEMPLATE,
    GENERIC_SCENE_PROMPT_TEMPLATE,
    GROUP_TEMPLATE,
    PERSPECTIVE_VIEW_TEMPLATE,
    POSE_PROMPT_TEMPLATE,
    PROMPT_ONLY_CARD_TYPES,
)

def card_type_info(card_type: str) -> dict[str, Any]:
    """Return metadata for a scene card type."""
    if card_type not in CARD_TYPES:
        raise ValueError(f"Unknown scene card type: {card_type}")
    return CARD_TYPES[card_type]


def scene_card_template_path(card_type: str, template_file: str) -> Path:
    """Return the on-disk template path for a scene card type."""
    if card_type.startswith("generic_"):
        return GENERIC_TEMPLATE_DIR / template_file
    return ILLUSTRIOUS_TEMPLATE_DIR / template_file


def get_scene_cards_dir(card_type: str) -> Path:
    """Return the configured directory for a scene card type."""
    return get_configured_dir(card_type_info(card_type)["path_key"])


def get_scene_cards_path_setting(card_type: str) -> str:
    """Return the configured path string for a scene card type."""
    return get_path_setting(card_type_info(card_type)["path_key"])


def empty_scene_card(card_type: str, kind: str | None = None) -> dict[str, Any]:
    """Return an empty card of the requested type and kind."""
    info = card_type_info(card_type)
    chosen = kind or info["default_kind"]
    if chosen == "group":
        return copy.deepcopy(GROUP_TEMPLATE)
    if card_type == "perspective":
        return copy.deepcopy(PERSPECTIVE_VIEW_TEMPLATE)
    if card_type == "generic_perspective":
        return copy.deepcopy(GENERIC_PERSPECTIVE_TEMPLATE)
    if card_type in {"generic_pose", "generic_expression"}:
        card = copy.deepcopy(GENERIC_SCENE_PROMPT_TEMPLATE)
        if chosen == "view":
            card["kind"] = "view"
        return card
    if card_type in PROMPT_ONLY_CARD_TYPES:
        return copy.deepcopy(EXPRESSION_PROMPT_TEMPLATE)
    if card_type in BASE_PROMPT_CARD_TYPES:
        card = copy.deepcopy(BASE_PROMPT_TEMPLATE)
        if chosen in {"image", "face"}:
            card["kind"] = chosen
        return card
    card = copy.deepcopy(POSE_PROMPT_TEMPLATE)
    if chosen in {"lora", "openpose"}:
        card["kind"] = chosen
    return card
