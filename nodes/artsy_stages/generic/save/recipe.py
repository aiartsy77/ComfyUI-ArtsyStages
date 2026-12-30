"""Recipe suffix tokens for multi-stage pipelines."""

from __future__ import annotations

from typing import Any

from ..upscale_backends import backend_recipe_token, normalize_backend
from ..stages import normalize_stage_settings
from .constants import RECIPE_BASELINE_TAPE, RECIPE_STAGE_ORDER
from .pipeline import stage_recipe_char, stage_settings_map


def build_recipe(
    stages: list[tuple[str, str, str, dict[str, Any]]],
    *,
    eye_enabled: bool | None,
    eye_strength: str,
    final_enabled: bool | None,
    upscale_backend: str = "illustrious",
) -> str:
    """Return a recipe suffix: _IPUHF tape plus optional backend, _ED, and _nofinal."""
    backend = normalize_backend(upscale_backend)
    by_name = stage_settings_map(stages)
    missing = normalize_stage_settings({"stage": "image", "enabled": False})
    tape_chars: list[str] = []
    for stage_name in RECIPE_STAGE_ORDER:
        settings = by_name.get(stage_name, missing)
        tape_chars.append(stage_recipe_char(settings, stage_name=stage_name, upscale_backend=backend))
    tape = "".join(tape_chars)
    extras: list[str] = []
    upscale_settings = by_name.get("upscale", missing)
    if upscale_settings.get("enabled") and backend != "illustrious":
        token = backend_recipe_token(backend)
        if token:
            extras.append(f"_{token}")
    if eye_enabled is True:
        extras.append("_ED")
    if final_enabled is False:
        extras.append("_nofinal")
    if tape == RECIPE_BASELINE_TAPE and not extras:
        return ""
    return f"_{tape}{''.join(extras)}"