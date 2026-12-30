"""Resolve save labels and gallery paths, then write the final image."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from ..shared.config import (
    CONFIG_PATH,
    SAVE_PROFILE_KREA2,
    generic_save_profile_choices,
    get_gallery_root,
    get_save_config,
    normalize_save_profile,
    save_mode_choices,
)
from .loras import parse_lora_tags
from .scene_cards import style_prompt_card_text
from .stages import STRENGTH_CHOICES, default_stage_cfg, normalize_stage_settings, resolve_stage_values
from .style_cards import (
    is_none_substrate_choice,
    load_style_card,
    resolve_style_selection,
    style_selection_with_weight_override,
)
from .upscale_backends import (
    backend_cfg,
    backend_checkpoint,
    backend_label,
    backend_recipe_token,
    normalize_backend,
)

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


def _as_text(value: Any) -> str:
    """Coerce a value to a stripped string."""
    if value is None:
        return ""
    return str(value).strip()


def _as_bool(value: Any, default: bool = False) -> bool:
    """Coerce a widget value to bool."""
    if isinstance(value, bool):
        return value
    if value in (None, ""):
        return default
    if isinstance(value, (int, float)):
        return bool(value)
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def format_weight(weight: float) -> str:
    """Format a LoRA weight without trailing zeros."""
    text = f"{float(weight):.4f}".rstrip("0").rstrip(".")
    return text or "0"


def sanitize_segment(value: str, fallback: str = "item") -> str:
    """Return a Windows-safe path segment."""
    text = UNSAFE_SEGMENT.sub("_", _as_text(value)).replace(" ", "_")
    text = re.sub(r"_+", "_", text).strip(" ._")
    return text or fallback


def first_lora_weight(text: str) -> float | None:
    """Return the first LoRA weight in a tag string, if any."""
    tags = parse_lora_tags(text or "")
    if not tags:
        if _as_text(text):
            return 1.0
        return None
    return float(tags[0]["model_weight"])


def first_lora_name(text: str) -> str:
    """Return the first LoRA name in a tag or bare filename."""
    tags = parse_lora_tags(text or "")
    if tags:
        return _as_text(tags[0]["name"])
    raw = _as_text(text)
    if not raw:
        return ""
    return Path(raw.replace("\\", "/")).stem


def card_id(card: dict[str, Any] | None, fallback: str) -> str:
    """Return a card id, then name, then fallback."""
    if not isinstance(card, dict):
        return fallback
    return _as_text(card.get("id")) or _as_text(card.get("name")) or fallback


def checkpoint_stem(name: str) -> str:
    """Return a checkpoint filename stem."""
    raw = _as_text(name).replace("\\", "/")
    if not raw:
        return "checkpoint"
    return Path(raw).stem or "checkpoint"


def style_entries(selection: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Return style selection entries."""
    if not isinstance(selection, dict):
        return []
    entries = selection.get("entries")
    return [item for item in entries if isinstance(item, dict)] if isinstance(entries, list) else []


def format_style_label(selection: dict[str, Any] | None, *, with_weight: bool) -> str:
    """Build a compact style label from selected style cards."""
    entries = style_entries(selection)
    if not entries:
        return "vanilla"
    parts: list[str] = []
    for item in entries:
        ident = sanitize_segment(_as_text(item.get("id")) or _as_text(item.get("name")), "style")
        if with_weight:
            ident = f"{ident}_{format_weight(float(item.get('weight') or 1.0))}"
        parts.append(ident)
    joined = "+".join(parts)
    if len(parts) == 1 or len(joined) <= 40:
        return joined
    extra = len(parts) - 1
    return f"{parts[0]}+{extra}"


def with_weight(label: str, weight: float | None) -> str:
    """Append a weight to a filename label when a LoRA weight is present."""
    if weight is None:
        return label
    return f"{label}_{format_weight(weight)}"


def mark_mixed(label: str, mixed: bool) -> str:
    """Append the non-uniform stage marker when needed."""
    return f"{label}~" if mixed else label


def stage_style_selection(
    settings: dict[str, Any],
    base_selection: dict[str, Any] | None,
) -> dict[str, Any]:
    """Return the style selection used by one stage."""
    if settings.get("override_style"):
        selection = resolve_style_selection(settings.get("style_selection") or "[]")
    else:
        selection = base_selection if isinstance(base_selection, dict) else {"entries": []}
    return style_selection_with_weight_override(
        selection,
        override=bool(settings.get("override_style_weight")),
        weight=float(settings.get("style_weight") or 1.0),
    )


def stage_substrate_id(settings: dict[str, Any], base_substrate: dict[str, Any] | None) -> str:
    """Return the substrate id used by one stage."""
    if settings.get("override_substrate"):
        choice = _as_text(settings.get("substrate"))
        if is_none_substrate_choice(choice):
            return "none"
        card = load_style_card("substrate", choice)
        return card_id(card, "substrate")
    return card_id(base_substrate, "none")


def stage_checkpoint(settings: dict[str, Any], base_checkpoint: str) -> str:
    """Return the checkpoint used by one stage."""
    if settings.get("override_checkpoint") and _as_text(settings.get("checkpoint")):
        return checkpoint_stem(settings["checkpoint"])
    return checkpoint_stem(base_checkpoint)


def effective_weight(
    settings: dict[str, Any] | None,
    *,
    override_key: str,
    value_key: str,
    base_weight: float | None,
) -> float | None:
    """Return a stage LoRA weight after applying an optional override."""
    if base_weight is None:
        if settings and settings.get(override_key):
            return float(settings.get(value_key) or 0.0)
        return None
    if settings and settings.get(override_key):
        return float(settings.get(value_key) or 0.0)
    return base_weight


def look_key(
    checkpoint: str,
    substrate: str,
    style: str,
) -> str:
    """Join checkpoint, substrate, and style into a look label."""
    return "_".join(
        (
            sanitize_segment(checkpoint, "checkpoint"),
            sanitize_segment(substrate, "none"),
            sanitize_segment(style, "vanilla"),
        )
    )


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
    return strength_recipe_char(_as_text(settings.get("strength")) or "medium")


def stage_settings_map(
    stages: list[tuple[str, str, str, dict[str, Any]]],
) -> dict[str, dict[str, Any]]:
    """Index connected stage settings by stage name."""
    return {stage_name: settings for stage_name, _, _, settings in stages}


def substrate_snapshot(card: dict[str, Any] | None) -> dict[str, str]:
    """Return compact substrate metadata for PNG embedding."""
    if not isinstance(card, dict) or not card:
        return {"id": "none", "name": ""}
    return {
        "id": card_id(card, "none"),
        "name": _as_text(card.get("name")),
    }


def style_loras_snapshot(selection: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Return style LoRA names and weights from a style selection."""
    snapshots: list[dict[str, Any]] = []
    for item in style_entries(selection):
        name = _as_text(item.get("name"))
        if not name:
            continue
        snapshots.append(
            {
                "id": _as_text(item.get("id")) or name,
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
    checkpoint = _as_text(resolved["checkpoint"])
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
        "strength": _as_text(resolved["settings"].get("strength")),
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


def labels_hash(payload: dict[str, Any]) -> str:
    """Return a short deterministic hash for a label payload."""
    encoded = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha1(encoded).hexdigest()[:6]


def empty_save_labels() -> dict[str, Any]:
    """Return an empty generic save-label payload."""
    return {"properties": {}}


def normalize_property_key(key: str) -> str:
    """Return a lowercase metadata key, or raise when the key is invalid."""
    text = _as_text(key).lower().replace(" ", "_")
    if not PROPERTY_KEY_RE.match(text):
        raise ValueError(f"Save property key must be lowercase snake_case: {key}")
    return text


def format_property_value(value: Any) -> str:
    """Convert a metadata value to a PNG-safe string."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        text = f"{value:.6f}".rstrip("0").rstrip(".")
        return text or "0"
    return _as_text(value)


def labels_properties(labels: dict[str, Any] | None) -> dict[str, str]:
    """Return generic metadata properties from old or new SAVE_LABELS payloads."""
    if not isinstance(labels, dict):
        return {}
    raw = labels.get("properties")
    if isinstance(raw, dict):
        return {str(key): format_property_value(value) for key, value in raw.items() if format_property_value(value)}
    tokens = labels.get("tokens")
    if isinstance(tokens, dict):
        return {str(key): format_property_value(value) for key, value in tokens.items() if format_property_value(value)}
    return {}


def copy_save_labels(labels: dict[str, Any] | None) -> dict[str, Any]:
    """Copy a SAVE_LABELS payload, creating an empty generic payload when missing."""
    if not isinstance(labels, dict):
        return empty_save_labels()
    copied = dict(labels)
    properties = labels_properties(labels)
    copied["properties"] = dict(properties)
    return copied


def add_save_property(labels: dict[str, Any] | None, key: str, value: Any) -> dict[str, Any]:
    """Return labels with one metadata property added or replaced."""
    payload = copy_save_labels(labels)
    name = normalize_property_key(key)
    text = format_property_value(value)
    properties = dict(payload.get("properties") or {})
    if text:
        properties[name] = text
    else:
        properties.pop(name, None)
    payload["properties"] = properties
    return payload


def render_generic_template(template: str, properties: dict[str, str]) -> str:
    """Fill `{token}` placeholders from generic save properties."""
    unknown = [name for name in TOKEN_RE.findall(template or "") if name not in properties]
    if unknown:
        raise ValueError(f"Unknown save property token(s): {', '.join(unknown)}")

    def replace(match: re.Match[str]) -> str:
        return _as_text(properties.get(match.group(1)))

    return TOKEN_RE.sub(replace, template or "")


def _filename_stem(value: str, fallback: str) -> str:
    """Return a sanitized file or card stem for gallery tokens."""
    raw = _as_text(value).replace("\\", "/")
    if not raw:
        return fallback
    return sanitize_segment(Path(raw).stem or raw, fallback)


def derive_generic_save_tokens(properties: dict[str, str]) -> dict[str, str]:
    """Add sanitized path tokens, including the combined Krea 2 look tag."""
    tokens = dict(properties)
    checkpoint = _filename_stem(tokens.get("checkpoint") or "", "checkpoint")
    style_lora = _filename_stem(
        tokens.get("style_lora") or tokens.get("style") or "",
        "vanilla",
    )
    style_prompt = _filename_stem(
        tokens.get("style_prompt") or tokens.get("style_prompt_key") or "",
        "none",
    )
    character_lora = _filename_stem(
        first_lora_name(tokens.get("character_lora") or "") or tokens.get("character_lora") or "",
        "none",
    )
    character = sanitize_segment(tokens.get("character") or "", "") or character_lora
    tokens["checkpoint"] = checkpoint
    tokens["style_lora"] = style_lora
    tokens["style_prompt"] = style_prompt
    tokens["character_lora"] = character_lora
    tokens["character"] = sanitize_segment(character, "none")
    tokens["seed"] = sanitize_segment(tokens.get("seed") or "", "0")
    tokens["tag"] = "_".join((checkpoint, style_lora, style_prompt, character_lora))
    if tokens.get("model"):
        tokens["model"] = sanitize_segment(tokens["model"], "model")
    tokens["project"] = sanitize_segment(tokens.get("project") or "", "")
    prompt_raw = _as_text(tokens.get("prompt") or "")
    tokens["prompt_key"] = sanitize_segment(_filename_stem(prompt_raw[:240], "prompt"), "prompt")
    return tokens


def generic_mode_choices(profile: str = SAVE_PROFILE_KREA2) -> list[str]:
    """Return config modes for a generic save profile, plus custom templates."""
    names = save_mode_choices(normalize_save_profile(profile))
    if "custom" not in names:
        names.append("custom")
    return names


def all_generic_mode_choices() -> list[str]:
    """Return every mode name across generic save profiles (for combo widgets)."""
    names: list[str] = []
    for profile in generic_save_profile_choices():
        for mode in generic_mode_choices(profile):
            if mode not in names:
                names.append(mode)
    return names or generic_mode_choices(SAVE_PROFILE_KREA2)


def coerce_generic_save_mode(profile: str, mode: str) -> str:
    """Return a mode name that exists on the profile, or custom / profile default."""
    chosen_profile = normalize_save_profile(profile) or SAVE_PROFILE_KREA2
    save = get_save_config(chosen_profile)
    modes = save.get("modes") if isinstance(save.get("modes"), dict) else {}
    chosen = _as_text(mode)
    default = _as_text(save.get("default_mode")) or (next(iter(modes), "") if modes else "")
    if chosen == "custom":
        return "custom"
    if chosen in modes:
        return chosen
    if default in modes:
        return default
    if modes:
        return next(iter(modes))
    return "custom"


MANUAL_IMAGE_SAVE_PROFILES = (
    "minimax_h3_image",
    "krea2",
    "moss",
    "illustrious",
)
MANUAL_EXTRA_SUBFOLDER_CHOICES = ("none", "date", "custom")


def build_manual_image_filename(
    *,
    include_datetime: bool,
    include_seed: bool,
    custom_name: str,
    seed: int,
    separator: str,
) -> str:
    """Build a filename stem from enabled parts."""
    parts: list[str] = []
    if include_datetime:
        parts.append(datetime.now().strftime("%Y%m%d_%H%M%S"))
    if include_seed:
        parts.append(str(int(seed)))
    custom = sanitize_segment(custom_name, "")
    if custom:
        parts.append(custom)
    sep = _as_text(separator) or "_"
    return sep.join(parts) if parts else "image"


def resolve_manual_image_save_path(
    *,
    profile: str,
    root_override: str = "",
    extra_subfolder: str = "none",
    custom_subfolder: str = "",
    include_datetime: bool = False,
    include_seed: bool = True,
    custom_name: str = "",
    seed: int = 0,
    separator: str = "_",
) -> tuple[str, str, str]:
    """Resolve a manual save path: gallery root (per profile config) / optional extra / filename."""
    chosen_profile = normalize_save_profile(profile) or MANUAL_IMAGE_SAVE_PROFILES[0]
    directory = get_gallery_root(root_override, profile=chosen_profile)
    extra = _as_text(extra_subfolder) or "none"
    if extra == "date":
        directory = directory / datetime.now().strftime("%Y-%m-%d")
    elif extra == "custom":
        segment = sanitize_segment(custom_subfolder, "")
        if segment:
            directory = directory / segment
    stem = build_manual_image_filename(
        include_datetime=include_datetime,
        include_seed=include_seed,
        custom_name=custom_name,
        seed=seed,
        separator=separator,
    )
    file_name = f"{sanitize_segment(stem, 'image')}.png"
    max_path = int(get_save_config(chosen_profile).get("max_path") or 0)
    directory, file_name = shorten_for_max_path(directory, file_name, max_path)
    full_path = directory / file_name
    return (
        str(full_path).replace("\\", "/"),
        str(directory).replace("\\", "/"),
        file_name,
    )


def resolve_generic_save_path(
    labels: dict[str, Any] | None,
    *,
    profile: str = SAVE_PROFILE_KREA2,
    mode: str = "",
    path: str = "{character}",
    filename: str = "{tag}_{seed}",
    root: str = "",
) -> tuple[str, str, str]:
    """Resolve a gallery path from generic save properties, config modes, or custom templates."""
    chosen_profile = normalize_save_profile(profile) or SAVE_PROFILE_KREA2
    save = get_save_config(chosen_profile)
    tokens = derive_generic_save_tokens(labels_properties(labels))
    gallery_root = get_gallery_root(root, profile=chosen_profile)
    chosen_mode = coerce_generic_save_mode(chosen_profile, _as_text(mode))
    directory = gallery_root
    if chosen_mode != "custom":
        modes = save.get("modes") if isinstance(save.get("modes"), dict) else {}
        if chosen_mode not in modes:
            raise ValueError(f"Unknown save mode: {chosen_mode}")
        spec = modes[chosen_mode] if isinstance(modes[chosen_mode], dict) else {}
        path = _as_text(spec.get("path"))
        filename = _as_text(spec.get("filename"))
        directory = directory / sanitize_segment(chosen_mode, "character")
    rendered_path = render_generic_template(path, tokens)
    for raw in rendered_path.replace("\\", "/").split("/"):
        cleaned = sanitize_segment(raw, "")
        if cleaned:
            directory = directory / cleaned
    stem = sanitize_segment(render_generic_template(filename, tokens), tokens.get("seed") or "image")
    file_name = stem if stem.lower().endswith(".png") else f"{stem}.png"
    max_path = int(save.get("max_path") or 0)
    directory, file_name = shorten_for_max_path(directory, file_name, max_path)
    full_path = directory / file_name
    return (
        str(full_path).replace("\\", "/"),
        str(directory).replace("\\", "/"),
        file_name,
    )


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
    character_lora = _as_text((character_card or {}).get("lora") if isinstance(character_card, dict) else "")
    clothing_lora = ""
    if isinstance(clothing_card, dict):
        clothing_fields = clothing_card.get("clothing") if isinstance(clothing_card.get("clothing"), dict) else {}
        clothing_lora = _as_text(clothing_fields.get("lora") or clothing_card.get("lora"))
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
    if eye_enabled and _as_text(eye_checkpoint):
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
        "project": sanitize_segment(project, "") if _as_text(project) else "",
        "group": sanitize_segment(group, "") if _as_text(group) else "",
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


def render_template(template: str, tokens: dict[str, str]) -> str:
    """Fill `{token}` placeholders and reject unknown names."""
    unknown = [name for name in TOKEN_RE.findall(template or "") if name not in ALLOWED_TOKENS]
    if unknown:
        raise ValueError(f"Unknown save template token(s): {', '.join(unknown)}")

    def replace(match: re.Match[str]) -> str:
        return _as_text(tokens.get(match.group(1)))

    return TOKEN_RE.sub(replace, template or "")


def render_path_segments(template: str, tokens: dict[str, str]) -> list[str]:
    """Render a path template and drop empty segments."""
    rendered = render_template(template, tokens)
    segments: list[str] = []
    for raw in rendered.replace("\\", "/").split("/"):
        cleaned = sanitize_segment(raw, "")
        if cleaned:
            segments.append(cleaned)
    return segments


def shorten_for_max_path(directory: Path, filename: str, max_path: int) -> tuple[Path, str]:
    """Shorten the filename when the full path would exceed max_path."""
    full = directory / filename
    if max_path <= 0 or len(str(full)) <= max_path:
        return directory, filename
    stem = Path(filename).stem
    suffix = Path(filename).suffix or ".png"
    budget = max(16, max_path - len(str(directory)) - len(suffix) - 1)
    shortened = sanitize_segment(stem[:budget], "image")
    return directory, f"{shortened}{suffix}"


def resolve_save_path(
    labels: dict[str, Any],
    *,
    mode: str = "",
    root: str = "",
    project: str = "",
    group: str = "",
) -> tuple[str, str, str]:
    """Resolve full path, directory, and filename from labels and config templates."""
    save = get_save_config()
    modes = save.get("modes") if isinstance(save.get("modes"), dict) else {}
    chosen = _as_text(mode) or _as_text(save.get("default_mode")) or "collection"
    if chosen not in modes:
        raise ValueError(f"Unknown save mode: {chosen}")
    spec = modes[chosen] if isinstance(modes[chosen], dict) else {}
    tokens = dict(labels.get("tokens") or {})
    if _as_text(project):
        tokens["project"] = sanitize_segment(project, "")
    if _as_text(group):
        tokens["group"] = sanitize_segment(group, "")
    tokens["mode"] = sanitize_segment(chosen, "collection")
    if chosen == "project" and not tokens.get("project"):
        raise ValueError("Project mode needs a project name.")
    gallery_root = get_gallery_root(root)
    directory = gallery_root / tokens["mode"]
    for segment in render_path_segments(_as_text(spec.get("path")), tokens):
        directory = directory / segment
    filename = sanitize_segment(render_template(_as_text(spec.get("filename")), tokens), tokens.get("seed") or "image")
    if not filename.lower().endswith(".png"):
        filename = f"{filename}.png"
    max_path = int(save.get("max_path") or 0)
    directory, filename = shorten_for_max_path(directory, filename, max_path)
    full_path = directory / filename
    return (
        str(full_path).replace("\\", "/"),
        str(directory).replace("\\", "/"),
        filename,
    )


def unique_path(path: Path, on_conflict: str) -> Path:
    """Return a write path, incrementing the stem when keeping both files."""
    if on_conflict != "increment" or not path.exists():
        return path
    stem = path.stem
    suffix = path.suffix
    index = 2
    while True:
        candidate = path.with_name(f"{stem}_{index}{suffix}")
        if not candidate.exists():
            return candidate
        index += 1


def scene_metadata(scene: dict[str, Any] | None) -> dict[str, str]:
    """Extract pose, perspective, and expression metadata from a resolved scene."""
    if not isinstance(scene, dict):
        return {}
    prompts = scene.get("prompts") if isinstance(scene.get("prompts"), dict) else {}
    return {
        "pose": _as_text(scene.get("pose_id") or scene.get("requested_pose_id")),
        "perspective": _as_text(scene.get("perspective_id") or scene.get("requested_perspective_id")),
        "expression": _as_text(scene.get("expression_id") or scene.get("requested_expression_id")),
        "combo": _as_text(scene.get("resolved_combo") or scene.get("combo")),
        "pose_prompt": _as_text(prompts.get("pose")),
        "perspective_prompt": _as_text(prompts.get("perspective")),
        "expression_prompt": _as_text(prompts.get("expression")),
    }


def write_png(image: Any, path: Path, metadata: dict[str, Any]) -> None:
    """Write one IMAGE tensor frame to a PNG with text metadata."""
    import numpy as np
    from PIL import Image, PngImagePlugin

    array = image.detach().cpu().numpy() if hasattr(image, "detach") else image
    pixels = np.clip(255.0 * array, 0, 255).astype(np.uint8)
    frame = Image.fromarray(pixels)
    info = PngImagePlugin.PngInfo()
    for key, value in metadata.items():
        if value in (None, ""):
            continue
        text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        info.add_text(str(key), text)
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.save(path, pnginfo=info)


class ResolveSaveLabels:
    """Build filename and folder tokens from cards, stages, and seed."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "seed": ("INT", {"default": 0, "min": 0, "max": 0xFFFFFFFFFFFFFFFF}),
                "checkpoint": ("STRING", {"default": "", "multiline": False}),
            },
            "optional": {
                "character_card": ("CHARACTER_CARD",),
                "clothing_card": ("CLOTHING_CARD",),
                "substrate_card": ("SUBSTRATE_CARD",),
                "style_selection": ("STYLE_SELECTION",),
                "style_prompt_card": ("STYLE_PROMPT_CARD",),
                "image_settings": ("STAGE_SETTINGS",),
                "polish_settings": ("STAGE_SETTINGS",),
                "upscale_settings": ("STAGE_SETTINGS",),
                "upscale_polish_settings": ("STAGE_SETTINGS",),
                "face_settings": ("STAGE_SETTINGS",),
                "eye_enabled": ("BOOLEAN", {"forceInput": True}),
                "eye_checkpoint": ("STRING", {"default": "", "forceInput": True}),
                "final_enabled": ("BOOLEAN", {"forceInput": True}),
                "eye_strength": ("STRING", {"default": "medium", "forceInput": True}),
                "upscale_backend": ("STRING", {"default": "illustrious", "forceInput": True}),
            },
        }

    RETURN_TYPES = ("SAVE_LABELS", "STRING")
    RETURN_NAMES = ("labels", "summary")
    FUNCTION = "resolve"
    CATEGORY = "ArtsyStages/Save"

    def resolve(
        self,
        seed: int = 0,
        checkpoint: str = "",
        character_card: dict[str, Any] | None = None,
        clothing_card: dict[str, Any] | None = None,
        substrate_card: dict[str, Any] | None = None,
        style_selection: dict[str, Any] | None = None,
        style_prompt_card: dict[str, Any] | None = None,
        image_settings: dict[str, Any] | None = None,
        polish_settings: dict[str, Any] | None = None,
        upscale_settings: dict[str, Any] | None = None,
        upscale_polish_settings: dict[str, Any] | None = None,
        face_settings: dict[str, Any] | None = None,
        eye_enabled: bool | None = None,
        eye_strength: str = "medium",
        eye_checkpoint: str = "",
        final_enabled: bool | None = None,
        upscale_backend: str = "illustrious",
    ) -> tuple[dict[str, Any], str]:
        labels = build_save_labels(
            seed=seed,
            checkpoint=checkpoint,
            character_card=character_card,
            clothing_card=clothing_card,
            substrate_card=substrate_card,
            style_selection=style_selection,
            style_prompt_card=style_prompt_card,
            image_settings=image_settings,
            polish_settings=polish_settings,
            upscale_settings=upscale_settings,
            upscale_polish_settings=upscale_polish_settings,
            face_settings=face_settings,
            eye_enabled=None if eye_enabled is None else _as_bool(eye_enabled, False),
            eye_strength=eye_strength,
            eye_checkpoint=eye_checkpoint,
            final_enabled=None if final_enabled is None else _as_bool(final_enabled, True),
            upscale_backend=upscale_backend,
        )
        tokens = labels["tokens"]
        summary = " | ".join(
            tokens[key]
            for key in ("character_w", "look_w", "clothing_w", "seed")
            if tokens.get(key)
        )
        if tokens.get("recipe"):
            summary = f"{summary} {tokens['recipe']}"
        return (labels, summary)


try:
    from comfy_api.internal import classproperty
except ImportError:

    def classproperty(method):  # type: ignore[misc]
        return property(method)


def _pick_illustrious_save_mode(value: str) -> str:
    """Match a mode string to configured Illustrious save modes."""
    choices = save_mode_choices()
    if not choices:
        return _as_text(value) or "collection"
    fallback = choices[0]
    clean = _as_text(value)
    if clean in choices:
        return clean
    by_lower = {name.lower(): name for name in choices}
    return by_lower.get(clean.lower(), fallback)


class SelectIllustriousSaveMode:
    """Pick an Illustrious gallery save mode for Resolve Save Path."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        modes = save_mode_choices()
        default = modes[0] if modes else "collection"
        return {
            "required": {
                "mode": (modes, {"default": default}),
            },
        }

    @classproperty
    def RETURN_TYPES(cls) -> tuple[list[str]]:
        return (save_mode_choices(),)

    RETURN_NAMES = ("mode",)
    FUNCTION = "select"
    CATEGORY = "ArtsyStages/Save"

    def select(self, mode: str) -> tuple[str]:
        return (_pick_illustrious_save_mode(mode),)

    @classmethod
    def IS_CHANGED(cls, mode: str = "") -> str:
        try:
            mtime = CONFIG_PATH.stat().st_mtime
        except OSError:
            mtime = 0.0
        return f"{mtime}|{_as_text(mode)}"


class ResolveSavePath:
    """Resolve gallery directory and filename from save labels and config templates."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        modes = save_mode_choices()
        return {
            "required": {
                "labels": ("SAVE_LABELS",),
                "mode": (modes, {"default": modes[0]}),
                "root": ("STRING", {"default": "", "multiline": False}),
                "project": ("STRING", {"default": "", "multiline": False}),
                "group": ("STRING", {"default": "", "multiline": False}),
            },
        }

    RETURN_TYPES = ("STRING", "STRING", "STRING")
    RETURN_NAMES = ("full_path", "directory", "filename")
    FUNCTION = "resolve"
    CATEGORY = "ArtsyStages/Save"

    def resolve(
        self,
        labels: dict[str, Any],
        mode: str = "collection",
        root: str = "",
        project: str = "",
        group: str = "",
    ) -> tuple[str, str, str]:
        return resolve_save_path(labels, mode=mode, root=root, project=project, group=group)

    @classmethod
    def IS_CHANGED(cls, labels: dict[str, Any] | None = None, **_kwargs: Any) -> str:
        try:
            mtime = CONFIG_PATH.stat().st_mtime
        except OSError:
            mtime = 0.0
        token = ""
        if isinstance(labels, dict):
            token = str((labels.get("tokens") or {}).get("hash") or "")
        return f"{mtime}|{token}"


class SaveImage:
    """Save the final image to a resolved gallery path with PNG metadata."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "images": ("IMAGE",),
                "full_path": ("STRING", {"default": "", "forceInput": True}),
                "on_conflict": (["increment", "overwrite"], {"default": "increment"}),
            },
            "optional": {
                "labels": ("SAVE_LABELS",),
                "scene": ("SCENE",),
            },
        }

    RETURN_TYPES = ("IMAGE", "STRING")
    RETURN_NAMES = ("images", "saved_path")
    FUNCTION = "save"
    OUTPUT_NODE = True
    CATEGORY = "ArtsyStages/Save"

    def save(
        self,
        images: Any,
        full_path: str,
        on_conflict: str = "increment",
        labels: dict[str, Any] | None = None,
        scene: dict[str, Any] | None = None,
    ) -> tuple[Any, str]:
        target = Path(_as_text(full_path))
        if not target.name:
            raise ValueError("Save path is empty.")
        metadata: dict[str, Any] = {}
        if isinstance(labels, dict):
            metadata.update(labels_properties(labels))
            tokens = labels.get("tokens") if isinstance(labels.get("tokens"), dict) else {}
            if tokens:
                metadata["upscale_backend"] = _as_text(labels.get("upscale_backend") or "illustrious")
                metadata["upscale_backend_label"] = _as_text(
                    labels.get("upscale_backend_label") or backend_label(metadata["upscale_backend"])
                )
                runs = labels.get("runs")
                if isinstance(runs, dict):
                    metadata["artsy_runs"] = runs
                    for run_key, run_payload in runs.items():
                        if not isinstance(run_payload, dict):
                            continue
                        prefix = f"artsy_{run_key}"
                        metadata[f"{prefix}_checkpoint"] = _as_text(run_payload.get("checkpoint"))
                        substrate = run_payload.get("substrate") if isinstance(run_payload.get("substrate"), dict) else {}
                        metadata[f"{prefix}_substrate"] = _as_text(substrate.get("id"))
                        metadata[f"{prefix}_style_prompt"] = _as_text(run_payload.get("style_prompt"))
                        metadata[f"{prefix}_style_loras"] = run_payload.get("style_loras") or []
                        metadata[f"{prefix}_cfg"] = run_payload.get("cfg")
        metadata.update(scene_metadata(scene))
        saved: list[str] = []
        frames = list(images)
        for index, frame in enumerate(frames):
            path = target if len(frames) == 1 else target.with_name(f"{target.stem}_{index}{target.suffix}")
            path = unique_path(path, on_conflict)
            write_png(frame, path, metadata)
            saved.append(str(path).replace("\\", "/"))
        return (images, saved[0] if saved else "")


class EmptySaveLabels:
    """Start a generic metadata chain for Save Image."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {"required": {}}

    RETURN_TYPES = ("SAVE_LABELS",)
    RETURN_NAMES = ("labels",)
    FUNCTION = "build"
    CATEGORY = "ArtsyStages/Save"

    def build(self) -> tuple[dict[str, Any]]:
        return (empty_save_labels(),)


class AddSaveProperty:
    """Add or replace one metadata property on a SAVE_LABELS payload."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "key": ("STRING", {"default": "", "multiline": False}),
                "value": ("STRING", {"default": "", "multiline": True}),
            },
            "optional": {
                "labels": ("SAVE_LABELS",),
                "text": ("STRING", {"forceInput": True}),
                "integer": ("INT", {"forceInput": True}),
                "number": ("FLOAT", {"forceInput": True}),
                "flag": ("BOOLEAN", {"forceInput": True}),
            },
        }

    RETURN_TYPES = ("SAVE_LABELS",)
    RETURN_NAMES = ("labels",)
    FUNCTION = "add"
    CATEGORY = "ArtsyStages/Save"

    def add(
        self,
        key: str,
        value: str = "",
        labels: dict[str, Any] | None = None,
        text: str | None = None,
        integer: int | None = None,
        number: float | None = None,
        flag: bool | None = None,
    ) -> tuple[dict[str, Any]]:
        chosen: Any = value
        if text is not None:
            chosen = text
        elif integer is not None:
            chosen = integer
        elif number is not None:
            chosen = number
        elif flag is not None:
            chosen = flag
        if not _as_text(key):
            raise ValueError("Add Save Property needs a property key.")
        return (add_save_property(labels, key, chosen),)


class ResolveGenericSavePath:
    """Resolve gallery path and filename from generic save properties and config modes."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        profiles = generic_save_profile_choices()
        default_profile = profiles[0] if profiles else SAVE_PROFILE_KREA2
        modes = all_generic_mode_choices()
        default_mode = generic_mode_choices(default_profile)[0] if modes else "custom"
        return {
            "required": {
                "labels": ("SAVE_LABELS",),
                "profile": (profiles, {"default": default_profile}),
                "mode": (modes, {"default": default_mode}),
                "path": ("STRING", {"default": "{character}", "multiline": False}),
                "filename": ("STRING", {"default": "{tag}_{seed}", "multiline": False}),
                "root": ("STRING", {"default": "", "multiline": False}),
            },
        }

    RETURN_TYPES = ("STRING", "STRING", "STRING")
    RETURN_NAMES = ("full_path", "directory", "filename")
    FUNCTION = "resolve"
    CATEGORY = "ArtsyStages/Save"

    def resolve(
        self,
        labels: dict[str, Any],
        profile: str = SAVE_PROFILE_KREA2,
        mode: str = "character",
        path: str = "{character}",
        filename: str = "{tag}_{seed}",
        root: str = "",
    ) -> tuple[str, str, str]:
        return resolve_generic_save_path(
            labels,
            profile=normalize_save_profile(profile),
            mode=mode,
            path=path,
            filename=filename,
            root=root,
        )

    @classmethod
    def IS_CHANGED(cls, labels: dict[str, Any] | None = None, **_kwargs: Any) -> str:
        try:
            mtime = CONFIG_PATH.stat().st_mtime
        except OSError:
            mtime = 0.0
        token = labels_hash(derive_generic_save_tokens(labels_properties(labels)))
        return f"{mtime}|{token}"


class ResolveManualImageSavePath:
    """Resolve save path for manual image workflows without card-based tokens."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "profile": (list(MANUAL_IMAGE_SAVE_PROFILES), {"default": MANUAL_IMAGE_SAVE_PROFILES[0]}),
                "extra_subfolder": (list(MANUAL_EXTRA_SUBFOLDER_CHOICES), {"default": "none"}),
                "custom_subfolder": ("STRING", {"default": "", "multiline": False}),
                "include_datetime": ("BOOLEAN", {"default": False}),
                "include_seed": ("BOOLEAN", {"default": True}),
                "custom_name": ("STRING", {"default": "", "multiline": False}),
                "separator": ("STRING", {"default": "_", "multiline": False}),
                "root_override": ("STRING", {"default": "", "multiline": False}),
            },
            "optional": {
                "seed": ("INT", {"default": 0, "min": 0, "max": 0xFFFFFFFFFFFFFFFF, "forceInput": True}),
            },
        }

    RETURN_TYPES = ("STRING", "STRING", "STRING")
    RETURN_NAMES = ("full_path", "directory", "filename")
    FUNCTION = "resolve"
    CATEGORY = "ArtsyStages/Save"

    def resolve(
        self,
        profile: str,
        extra_subfolder: str = "none",
        custom_subfolder: str = "",
        include_datetime: bool = False,
        include_seed: bool = True,
        custom_name: str = "",
        separator: str = "_",
        root_override: str = "",
        seed: int = 0,
    ) -> tuple[str, str, str]:
        if not include_datetime and not include_seed and not _as_text(custom_name):
            raise ValueError("Pick at least one filename part: datetime, seed, or custom name.")
        return resolve_manual_image_save_path(
            profile=profile,
            root_override=root_override,
            extra_subfolder=extra_subfolder,
            custom_subfolder=custom_subfolder,
            include_datetime=include_datetime,
            include_seed=include_seed,
            custom_name=custom_name,
            seed=seed,
            separator=separator,
        )

    @classmethod
    def IS_CHANGED(cls, **_kwargs: Any) -> str:
        try:
            return str(CONFIG_PATH.stat().st_mtime)
        except OSError:
            return "0"


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_ResolveSaveLabels": ResolveSaveLabels,
    "ArtsyStages_SelectIllustriousSaveMode": SelectIllustriousSaveMode,
    "ArtsyStages_ResolveSavePath": ResolveSavePath,
    "ArtsyStages_EmptySaveLabels": EmptySaveLabels,
    "ArtsyStages_AddSaveProperty": AddSaveProperty,
    "ArtsyStages_ResolveGenericSavePath": ResolveGenericSavePath,
    "ArtsyStages_ResolveManualImageSavePath": ResolveManualImageSavePath,
    "ArtsyStages_SaveImage": SaveImage,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_ResolveSaveLabels": "Resolve Save Labels",
    "ArtsyStages_SelectIllustriousSaveMode": "Select Illustrious Save Mode",
    "ArtsyStages_ResolveSavePath": "Resolve Save Path",
    "ArtsyStages_EmptySaveLabels": "Empty Save Labels",
    "ArtsyStages_AddSaveProperty": "Add Save Property",
    "ArtsyStages_ResolveGenericSavePath": "Resolve Generic Save Path",
    "ArtsyStages_ResolveManualImageSavePath": "Resolve Manual Image Save Path",
    "ArtsyStages_SaveImage": "Save Image",
}
