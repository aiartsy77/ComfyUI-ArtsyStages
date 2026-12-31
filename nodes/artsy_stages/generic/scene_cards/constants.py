"""Scene card types, templates, and extension constants."""

from __future__ import annotations

import re
from typing import Any

CARD_EXTENSIONS = {".yaml", ".yml"}
SAFE_SEGMENT = re.compile(r"[^A-Za-z0-9._ -]+")
SAFE_ID = re.compile(r"[^A-Za-z0-9._-]+")

VISIBLE_TEMPLATE = {"front": False, "rear": False}
FRAMING_TEMPLATE = {
    "face": False,
    "torso": False,
    "hips": False,
    "thighs": False,
    "legs": False,
    "full_body": False,
}

PERSPECTIVE_VIEW_TEMPLATE: dict[str, Any] = {
    "id": "",
    "name": "",
    "kind": "view",
    "prompt": "",
    "zoom": 4,
    "facing": "front",
    "visible": {"front": True, "rear": False},
    "framing": {
        "face": False,
        "torso": True,
        "hips": True,
        "thighs": False,
        "legs": False,
        "full_body": False,
    },
    "tags": [],
    "notes": "",
}

EXPRESSION_PROMPT_TEMPLATE: dict[str, Any] = {
    "id": "",
    "name": "",
    "kind": "prompt",
    "prompt": "",
    "tags": [],
    "notes": "",
}

BASE_PROMPT_TEMPLATE: dict[str, Any] = {
    "id": "",
    "name": "",
    "kind": "image",
    "prompt": "",
    "tags": [],
    "notes": "",
}

POSE_PROMPT_TEMPLATE: dict[str, Any] = {
    "id": "",
    "name": "",
    "kind": "prompt",
    "prompt": "",
    "lora": "",
    "trigger": "",
    "openpose": "",
    "override_perspective": False,
    "zoom": 0,
    "visible": dict(VISIBLE_TEMPLATE),
    "framing": dict(FRAMING_TEMPLATE),
    "tags": [],
    "notes": "",
}

GROUP_TEMPLATE: dict[str, Any] = {
    "id": "",
    "name": "",
    "kind": "group",
    "members": [],
    "tags": [],
    "notes": "",
}

GENERIC_SCENE_PROMPT_TEMPLATE: dict[str, Any] = {
    "id": "",
    "name": "",
    "kind": "prompt",
    "prompt": "",
    "tags": [],
    "notes": "",
}

GENERIC_PERSPECTIVE_TEMPLATE: dict[str, Any] = {
    "id": "",
    "name": "",
    "kind": "view",
    "prompt": "",
    "tags": [],
    "notes": "",
}

CARD_TYPES: dict[str, dict[str, Any]] = {
    "perspective": {
        "path_key": "perspective_cards",
        "template_file": "perspective_card.yaml",
        "default_kind": "view",
        "kinds": {"view", "group"},
        "label": "perspective",
        "output_type": "PERSPECTIVE_CARD",
        "node_class": "ArtsyStages_LoadPerspectiveCard",
        "display_name": "Load Perspective Card",
        "favorites_file": "perspective_card_favorites.json",
    },
    "expression": {
        "path_key": "expression_cards",
        "template_file": "expression_card.yaml",
        "default_kind": "prompt",
        "kinds": {"prompt", "group"},
        "label": "expression",
        "output_type": "EXPRESSION_CARD",
        "node_class": "ArtsyStages_LoadExpressionCard",
        "display_name": "Load Expression Card",
        "favorites_file": "expression_card_favorites.json",
    },
    "pose": {
        "path_key": "pose_cards",
        "template_file": "pose_card.yaml",
        "default_kind": "prompt",
        "kinds": {"prompt", "lora", "openpose", "group"},
        "label": "pose",
        "output_type": "POSE_CARD",
        "node_class": "ArtsyStages_LoadPoseCard",
        "display_name": "Load Pose Card",
        "favorites_file": "pose_card_favorites.json",
    },
    "generic_perspective": {
        "path_key": "generic_perspective_cards",
        "template_file": "perspective_card.yaml",
        "default_kind": "view",
        "kinds": {"view", "group"},
        "label": "generic perspective",
        "output_type": "PERSPECTIVE_CARD",
        "node_class": "ArtsyStages_LoadGenericPerspectiveCard",
        "display_name": "Load Generic Perspective Card",
        "favorites_file": "generic_perspective_card_favorites.json",
    },
    "generic_expression": {
        "path_key": "generic_expression_cards",
        "template_file": "expression_card.yaml",
        "default_kind": "prompt",
        "kinds": {"prompt", "group"},
        "label": "generic expression",
        "output_type": "EXPRESSION_CARD",
        "node_class": "ArtsyStages_LoadGenericExpressionCard",
        "display_name": "Load Generic Expression Card",
        "favorites_file": "generic_expression_card_favorites.json",
    },
    "generic_pose": {
        "path_key": "generic_pose_cards",
        "template_file": "pose_card.yaml",
        "default_kind": "prompt",
        "kinds": {"prompt", "group"},
        "label": "generic pose",
        "output_type": "POSE_CARD",
        "node_class": "ArtsyStages_LoadGenericPoseCard",
        "display_name": "Load Generic Pose Card",
        "favorites_file": "generic_pose_card_favorites.json",
    },
    "base_prompt": {
        "path_key": "base_prompt_cards",
        "template_file": "base_prompt_card.yaml",
        "default_kind": "image",
        "kinds": {"image", "face", "negative", "eye"},
        "label": "base prompt",
        "output_type": "BASE_PROMPT_CARD",
        "node_class": "ArtsyStages_LoadBasePromptCard",
        "display_name": "Load Base Prompt Card",
        "favorites_file": "base_prompt_card_favorites.json",
    },
    "style_prompt": {
        "path_key": "style_prompt_cards",
        "template_file": "style_prompt_card.yaml",
        "default_kind": "prompt",
        "kinds": {"prompt"},
        "label": "style prompt",
        "output_type": "STYLE_PROMPT_CARD",
        "node_class": "ArtsyStages_LoadStylePromptCard",
        "display_name": "Load Style Prompt Card",
        "favorites_file": "style_prompt_card_favorites.json",
    },
    "krea2_base_prompt": {
        "path_key": "krea2_base_prompt_cards",
        "template_file": "base_prompt_card.yaml",
        "default_kind": "image",
        "kinds": {"image", "face", "negative", "eye"},
        "label": "Krea 2 base prompt",
        "output_type": "BASE_PROMPT_CARD",
        "node_class": "ArtsyStages_LoadKrea2BasePromptCard",
        "display_name": "Load Krea 2 Base Prompt Card",
        "favorites_file": "krea2_base_prompt_card_favorites.json",
    },
    "krea2_style_prompt": {
        "path_key": "krea2_style_prompt_cards",
        "template_file": "style_prompt_card.yaml",
        "default_kind": "prompt",
        "kinds": {"prompt"},
        "label": "Krea 2 style prompt",
        "output_type": "STYLE_PROMPT_CARD",
        "node_class": "ArtsyStages_LoadKrea2StylePromptCard",
        "display_name": "Load Krea 2 Style Prompt Card",
        "favorites_file": "krea2_style_prompt_card_favorites.json",
    },
    "minimax_h3_image_base_prompt": {
        "path_key": "minimax_h3_image_base_prompt_cards",
        "template_file": "base_prompt_card.yaml",
        "default_kind": "image",
        "kinds": {"image", "face", "negative", "eye"},
        "label": "MiniMax H3 base prompt",
        "output_type": "BASE_PROMPT_CARD",
        "node_class": "ArtsyStages_LoadMinimaxH3ImageBasePromptCard",
        "display_name": "Load MiniMax H3 Image Base Prompt Card",
        "favorites_file": "minimax_h3_image_base_prompt_card_favorites.json",
    },
    "minimax_h3_image_style_prompt": {
        "path_key": "minimax_h3_image_style_prompt_cards",
        "template_file": "style_prompt_card.yaml",
        "default_kind": "prompt",
        "kinds": {"prompt"},
        "label": "MiniMax H3 style prompt",
        "output_type": "STYLE_PROMPT_CARD",
        "node_class": "ArtsyStages_LoadMinimaxH3ImageStylePromptCard",
        "display_name": "Load MiniMax H3 Image Style Prompt Card",
        "favorites_file": "minimax_h3_image_style_prompt_card_favorites.json",
    },
    "extra": {
        "path_key": "extra_cards",
        "template_file": "extra_card.yaml",
        "default_kind": "prompt",
        "kinds": {"prompt"},
        "label": "extra",
        "output_type": "EXTRA_CARD",
        "node_class": "ArtsyStages_LoadExtraCard",
        "display_name": "Load Extra Card",
        "favorites_file": "extra_card_favorites.json",
    },
}

FACING_VALUES = {"front", "rear", "side", "three_quarter"}
BASE_PROMPT_CARD_TYPES = {"base_prompt", "krea2_base_prompt", "minimax_h3_image_base_prompt"}
STYLE_PROMPT_CARD_TYPES = {"style_prompt", "krea2_style_prompt", "minimax_h3_image_style_prompt"}
PROMPT_ONLY_CARD_TYPES = {"expression", "extra"} | STYLE_PROMPT_CARD_TYPES
