"""Illustrious pipeline save labels (tokens, recipe, runs)."""

from __future__ import annotations

from typing import Any

from ..stages import normalize_stage_settings
from ..upscale_backends import backend_label, normalize_backend
from .look import (
    effective_weight,
    format_style_label,
    look_key,
    mark_mixed,
    stage_checkpoint,
    stage_style_selection,
    stage_substrate_id,
    with_weight,
)
from .pipeline import collect_connected_stages
from .properties import labels_hash
from .recipe import build_recipe
from .runs import build_save_runs
from .util import as_text, card_id, checkpoint_stem, first_lora_name, first_lora_weight, sanitize_segment


def build_save_labels(
    *,
    seed: int = 0,
    checkpoint: str = "",
    character_card: dict[str, Any] | None = None,
    clothing_card: dict[str, Any] | None = None,
    substrate_card: dict[str, Any] | None = None,
    style_selection: dict[str, Any] | None = None,
    image_settings: dict[str, Any] | None = None,
    polish_settings: dict[str, Any] | None = None,
    upscale_settings: dict[str, Any] | None = None,
    upscale_polish_settings: dict[str, Any] | None = None,
    face_settings: dict[str, Any] | None = None,
    eye_enabled: bool | None = None,
    eye_strength: str = "medium",
    eye_checkpoint: str = "",
    final_enabled: bool | None = None,
    project: str = "",
    group: str = "",
    upscale_backend: str = "illustrious",
    style_prompt_card: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build folder and filename tokens from cards and stage settings."""
    character = sanitize_segment(card_id(character_card, "character"), "character")
    clothing = sanitize_segment(card_id(clothing_card, "default"), "default")
    character_lora = as_text((character_card or {}).get("lora") if isinstance(character_card, dict) else "")
    clothing_lora = ""
    if isinstance(clothing_card, dict):
        clothing_fields = clothing_card.get("clothing") if isinstance(clothing_card.get("clothing"), dict) else {}
        clothing_lora = as_text(clothing_fields.get("lora") or clothing_card.get("lora"))
    character_weight = first_lora_weight(character_lora)
    clothing_weight = first_lora_weight(clothing_lora)
    character_lora_name = first_lora_name(character_lora)
    stages = collect_connected_stages(
        image_settings,
        polish_settings,
        upscale_settings,
        upscale_polish_settings,
        face_settings,
    )
    backend = normalize_backend(upscale_backend)
    enabled_stages = [item for item in stages if item[3]["enabled"]]
    look_stages = [
        item
        for item in enabled_stages
        if not (item[0] == "upscale" and backend != "illustrious")
    ] or (
        [("image", "noimage", "i", normalize_stage_settings({"stage": "image"}))]
    )
    looks: list[tuple[str, str, str]] = []
    looks_w: list[tuple[str, str, str]] = []
    char_weights: list[float | None] = []
    cloth_weights: list[float | None] = []
    char_loras: list[str] = []
    for _name, _skip, _abbr, settings in look_stages:
        style = stage_style_selection(settings, style_selection)
        substrate = stage_substrate_id(settings, substrate_card)
        ckpt = stage_checkpoint(settings, checkpoint)
        looks.append((ckpt, substrate, format_style_label(style, with_weight=False)))
        looks_w.append((ckpt, substrate, format_style_label(style, with_weight=True)))
        char_weights.append(
            effective_weight(
                settings,
                override_key="override_char_weight",
                value_key="char_weight",
                base_weight=character_weight,
            )
        )
        cloth_weights.append(
            effective_weight(
                settings,
                override_key="override_clothing_weight",
                value_key="clothing_weight",
                base_weight=clothing_weight,
            )
        )
        char_loras.append(character_lora_name)
    if eye_enabled and as_text(eye_checkpoint):
        eye_ckpt = checkpoint_stem(eye_checkpoint)
        if looks and eye_ckpt != looks[0][0]:
            looks.append((eye_ckpt, looks[0][1], looks[0][2]))
            looks_w.append((eye_ckpt, looks_w[0][1], looks_w[0][2]))
    primary_look = looks[0]
    primary_look_w = looks_w[0]
    look_mixed = len(set(looks)) > 1
    image_char_weight = char_weights[0] if char_weights else character_weight
    image_cloth_weight = cloth_weights[0] if cloth_weights else clothing_weight
    char_mixed = len({(name, weight) for name, weight in zip(char_loras, char_weights)}) > 1
    cloth_mixed = len(set(cloth_weights)) > 1
    style_label = format_style_label(style_selection, with_weight=False)
    style_label_w = format_style_label(style_selection, with_weight=True)
    if look_stages:
        image_style = stage_style_selection(look_stages[0][3], style_selection)
        style_label = format_style_label(image_style, with_weight=False)
        style_label_w = format_style_label(image_style, with_weight=True)
        if len({format_style_label(stage_style_selection(item[3], style_selection), with_weight=True) for item in look_stages}) > 1:
            style_label = mark_mixed(style_label, True)
            style_label_w = mark_mixed(style_label_w, True)
    recipe = build_recipe(
        stages,
        eye_enabled=eye_enabled,
        eye_strength=eye_strength,
        final_enabled=final_enabled,
        upscale_backend=backend,
    )
    tokens = {
        "character": mark_mixed(character, char_mixed),
        "character_w": mark_mixed(with_weight(character, image_char_weight), char_mixed),
        "clothing": mark_mixed(clothing, cloth_mixed),
        "clothing_w": mark_mixed(with_weight(clothing, image_cloth_weight), cloth_mixed),
        "style": style_label,
        "style_w": style_label_w,
        "checkpoint": sanitize_segment(primary_look[0], "checkpoint"),
        "substrate": sanitize_segment(primary_look[1], "none"),
        "look": mark_mixed(look_key(*primary_look), look_mixed),
        "look_w": mark_mixed(look_key(*primary_look_w), look_mixed),
        "seed": str(int(seed)),
        "project": sanitize_segment(project, "") if as_text(project) else "",
        "group": sanitize_segment(group, "") if as_text(group) else "",
        "recipe": recipe,
        "mode": "",
        "hash": "",
    }
    runs = build_save_runs(
        checkpoint=checkpoint,
        substrate_card=substrate_card,
        style_selection=style_selection,
        style_prompt_card=style_prompt_card,
        image_settings=image_settings,
        upscale_settings=upscale_settings,
        face_settings=face_settings,
        upscale_backend=backend,
    )
    hash_payload = {
        "tokens": {key: value for key, value in tokens.items() if key != "hash"},
        "character_lora": character_lora_name,
        "looks": looks_w,
        "char_weights": char_weights,
        "cloth_weights": cloth_weights,
        "recipe": recipe,
        "seed": int(seed),
        "upscale_backend": backend,
        "runs": runs,
    }
    tokens["hash"] = labels_hash(hash_payload)
    return {
        "tokens": tokens,
        "seed": int(seed),
        "character_mixed": char_mixed,
        "clothing_mixed": cloth_mixed,
        "look_mixed": look_mixed,
        "recipe": recipe,
        "upscale_backend": backend,
        "upscale_backend_label": backend_label(backend),
        "runs": runs,
    }