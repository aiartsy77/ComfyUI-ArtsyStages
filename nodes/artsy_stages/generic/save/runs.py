"""Per-stage run metadata embedded in saved PNGs."""

from __future__ import annotations

from typing import Any

from ..scene_cards import style_prompt_card_text
from ..stages import default_stage_cfg, normalize_stage_settings, resolve_stage_values
from ..upscale_backends import backend_cfg, backend_checkpoint, normalize_backend
from .look import style_entries
from .util import as_text, card_id


def substrate_snapshot(card: dict[str, Any] | None) -> dict[str, str]:
    """Return compact substrate metadata for PNG embedding."""
    if not isinstance(card, dict) or not card:
        return {"id": "none", "name": ""}
    return {
        "id": card_id(card, "none"),
        "name": as_text(card.get("name")),
    }


def style_loras_snapshot(selection: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Return style LoRA names and weights from a style selection."""
    snapshots: list[dict[str, Any]] = []
    for item in style_entries(selection):
        name = as_text(item.get("name"))
        if not name:
            continue
        snapshots.append(
            {
                "id": as_text(item.get("id")) or name,
                "name": name,
                "weight": float(item.get("weight") or 1.0),
            }
        )
    return snapshots


def resolve_run_cfg(
    settings: dict[str, Any] | None,
    *,
    stage: str,
    upscale_backend: str,
) -> float:
    """Return the CFG encoded for save metadata."""
    normalized = normalize_stage_settings(settings)
    if normalized.get("override_cfg"):
        return float(normalized["cfg"])
    backend = normalize_backend(upscale_backend)
    if stage == "upscale" and backend != "illustrious":
        return backend_cfg(backend)
    return default_stage_cfg(stage)


def stage_run_snapshot(
    settings: dict[str, Any] | None,
    *,
    stage: str,
    base_checkpoint: str,
    base_substrate_card: dict[str, Any] | None,
    base_style_selection: dict[str, Any] | None,
    base_style_prompt_card: dict[str, Any] | None,
    upscale_backend: str,
) -> dict[str, Any]:
    """Resolve one stage's look and sampler settings for PNG metadata."""
    resolved = resolve_stage_values(
        settings,
        base_checkpoint=base_checkpoint,
        base_substrate_card=base_substrate_card,
        base_style_selection=base_style_selection,
        base_style_prompt_card=base_style_prompt_card,
    )
    checkpoint = as_text(resolved["checkpoint"])
    backend = normalize_backend(upscale_backend)
    if stage == "upscale" and backend != "illustrious":
        backend_ckpt = backend_checkpoint(backend)
        if backend_ckpt:
            checkpoint = backend_ckpt
    return {
        "enabled": bool(resolved["enabled"]),
        "checkpoint": checkpoint,
        "substrate": substrate_snapshot(resolved["substrate_card"]),
        "style_prompt": style_prompt_card_text(resolved["style_prompt_card"]),
        "style_loras": style_loras_snapshot(resolved["style_selection"]),
        "cfg": resolve_run_cfg(resolved["settings"], stage=stage, upscale_backend=upscale_backend),
        "steps": int(resolved["steps"]),
        "denoise": float(resolved["denoise"]),
        "strength": as_text(resolved["settings"].get("strength")),
    }


def build_save_runs(
    *,
    checkpoint: str,
    substrate_card: dict[str, Any] | None,
    style_selection: dict[str, Any] | None,
    style_prompt_card: dict[str, Any] | None,
    image_settings: dict[str, Any] | None,
    upscale_settings: dict[str, Any] | None,
    face_settings: dict[str, Any] | None,
    upscale_backend: str,
) -> dict[str, Any]:
    """Build per-stage run metadata for sampler, upscale, and face detailer."""
    shared = {
        "base_checkpoint": checkpoint,
        "base_substrate_card": substrate_card,
        "base_style_selection": style_selection,
        "base_style_prompt_card": style_prompt_card,
        "upscale_backend": upscale_backend,
    }
    return {
        "sampler": stage_run_snapshot(image_settings, stage="image", **shared),
        "upscale": stage_run_snapshot(upscale_settings, stage="upscale", **shared),
        "face": stage_run_snapshot(face_settings, stage="face", **shared),
    }