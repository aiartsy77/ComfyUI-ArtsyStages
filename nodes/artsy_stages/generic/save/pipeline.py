"""Connected pipeline stages and recipe tape digits."""

from __future__ import annotations

from typing import Any

from ..stages import STRENGTH_CHOICES, normalize_stage_settings
from ..upscale_backends import normalize_backend
from .constants import RECIPE_STAGE_ORDER, STRENGTH_NUM, STAGE_INPUTS
from .util import as_text


def collect_connected_stages(
    image_settings: dict[str, Any] | None,
    polish_settings: dict[str, Any] | None,
    upscale_settings: dict[str, Any] | None,
    upscale_polish_settings: dict[str, Any] | None,
    face_settings: dict[str, Any] | None,
) -> list[tuple[str, str, str, dict[str, Any]]]:
    """Return connected stage settings with recipe tokens."""
    raw = {
        "image_settings": image_settings,
        "polish_settings": polish_settings,
        "upscale_settings": upscale_settings,
        "upscale_polish_settings": upscale_polish_settings,
        "face_settings": face_settings,
    }
    connected: list[tuple[str, str, str, dict[str, Any]]] = []
    for input_name, stage_name, skip_token, strength_token in STAGE_INPUTS:
        settings = raw[input_name]
        if isinstance(settings, dict):
            connected.append((stage_name, skip_token, strength_token, normalize_stage_settings(settings)))
    return connected


def strength_recipe_char(strength: str) -> str:
    """Map a stage strength to a recipe digit."""
    chosen = strength if strength in STRENGTH_CHOICES else "medium"
    return STRENGTH_NUM[chosen]


def stage_recipe_char(settings: dict[str, Any], *, stage_name: str, upscale_backend: str) -> str:
    """Return N or a strength digit for one pipeline stage."""
    if not settings.get("enabled"):
        return "N"
    backend = normalize_backend(upscale_backend)
    if stage_name == "upscale" and backend != "illustrious":
        return "N"
    return strength_recipe_char(as_text(settings.get("strength")) or "medium")


def stage_settings_map(
    stages: list[tuple[str, str, str, dict[str, Any]]],
) -> dict[str, dict[str, Any]]:
    """Index connected stage settings by stage name."""
    return {stage_name: settings for stage_name, _, _, settings in stages}