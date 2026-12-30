"""Shared constants for save label and path resolution."""

from __future__ import annotations

import re

TOKEN_RE = re.compile(r"\{([a-z][a-z0-9_]*)\}")
PROPERTY_KEY_RE = re.compile(r"^[a-z][a-z0-9_]*$")
UNSAFE_SEGMENT = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')
STRENGTH_NUM = {
    "light": "1",
    "medium": "2",
    "strong": "3",
    "very_strong": "4",
}
RECIPE_STAGE_ORDER = ("image", "polish", "upscale", "upscale_polish", "face")
RECIPE_BASELINE_TAPE = "2NNNN"
ALLOWED_TOKENS = {
    "character",
    "character_w",
    "clothing",
    "clothing_w",
    "style",
    "style_w",
    "look",
    "look_w",
    "checkpoint",
    "substrate",
    "seed",
    "project",
    "group",
    "recipe",
    "mode",
    "hash",
}
STAGE_INPUTS = (
    ("image_settings", "image", "noimage", "i"),
    ("polish_settings", "polish", "nopolish", "bp"),
    ("upscale_settings", "upscale", "noupscale", "u"),
    ("upscale_polish_settings", "upscale_polish", "noupscalepolish", "up"),
    ("face_settings", "face", "noface", "f"),
)
MANUAL_IMAGE_SAVE_PROFILES = (
    "minimax_h3_image",
    "krea2",
    "moss",
    "illustrious",
)
MANUAL_EXTRA_SUBFOLDER_CHOICES = ("none", "date", "custom")