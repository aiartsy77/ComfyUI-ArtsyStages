"""Seed, per-stage settings, and stage override resolving."""

from __future__ import annotations

import math
from typing import Any

from .loras import empty_lora_stack, format_lora_tag, normalize_lora_stack
from .scene_cards import (
    empty_style_prompt_card,
    load_style_prompt_card_choice,
    resolve_scene_card_path,
)
from .style_cards import (
    is_none_substrate_choice,
    load_substrate_card_choice,
    resolve_style_card_path,
    resolve_style_selection,
)

STAGE_CHOICES = ("image", "polish", "upscale", "face")
STRENGTH_CHOICES = ("light", "medium", "strong", "very_strong")
EXTRA_MODE_CHOICES = ("pass through", "override", "append")
TILE_MODE_CHOICES = ("upscaled resolution", "1024", "base resolution")
RESOLUTION_MODE_CHOICES = ("pixels", "megapixels")
RATIO_CHOICES = ("1:1", "5:4", "4:5", "4:3", "3:4", "3:2", "2:3", "16:9", "9:16", "2:1", "1:2")
TABLE_MEGAPIXELS = (0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0)
DEFAULT_BASE_WIDTH = 832
DEFAULT_BASE_HEIGHT = 1216
DEFAULT_UPSCALE_BY = 1.4
DEFAULT_MEGAPIXELS = 1.0
DEFAULT_RATIO = "2:3"
DEFAULT_UPSCALE_MEGAPIXELS = 2.0
PIXEL_MULTIPLE = 32
PIXEL_MULTIPLE_CHOICES = ("1", "16", "32", "64")
MP_PIXELS = 1_000_000
DEFAULT_EYE_PROMPT = (
    "<eyecolor>, (detailed eyes:1.2), (detailed irises:1.1), perfect smooth skin, <skin>, "
    "eye highlights, clear iris, round iris, round pupil, black pupils"
)
REFINE_PRESETS: dict[str, tuple[int, float]] = {
    "light": (4, 0.10),
    "medium": (8, 0.20),
    "strong": (12, 0.30),
    "very_strong": (20, 0.50),
}

# Image keeps denoise at 1.0 and scales steps. Refine stages use the polish table.
DEFAULT_STAGE_CFG: dict[str, float] = {
    "image": 3.0,
    "polish": 3.0,
    "upscale": 3.0,
    "face": 3.0,
}


def default_stage_cfg(stage: str) -> float:
    """Return the default sampler CFG for a stage."""
    chosen = _as_text(stage) or "image"
    return float(DEFAULT_STAGE_CFG.get(chosen, DEFAULT_STAGE_CFG["image"]))


STRENGTH_PRESETS: dict[str, dict[str, tuple[int, float]]] = {
    "image": {
        "light": (16, 1.0),
        "medium": (24, 1.0),
        "strong": (32, 1.0),
        "very_strong": (40, 1.0),
    },
    "polish": REFINE_PRESETS,
    "upscale": REFINE_PRESETS,
    "face": REFINE_PRESETS,
    "eye": REFINE_PRESETS,
}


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


def _as_float(value: Any, default: float = 0.0) -> float:
    """Coerce a widget value to float."""
    if isinstance(value, bool) or value is None or value == "":
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def checkpoint_choices() -> list[str]:
    """Return installed checkpoint filenames for COMBO widgets."""
    try:
        import folder_paths

        names = folder_paths.get_filename_list("checkpoints")
        if names:
            return names
    except Exception:
        pass
    return [""]


def lora_choices() -> list[str]:
    """Return installed LoRA filenames, with an empty first choice for optional slots."""
    try:
        import folder_paths

        names = folder_paths.get_filename_list("loras")
        if names:
            return [""] + list(names)
    except Exception:
        pass
    return [""]


def build_eye_lora_stack(
    lora_1: str = "",
    weight_1: float = 1.0,
    lora_2: str = "",
    weight_2: float = 1.0,
) -> dict[str, Any]:
    """Build a LoRA stack from the optional eye-detailer LoRA slots."""
    from .loras import build_manual_lora_stack

    return build_manual_lora_stack((lora_1, weight_1), (lora_2, weight_2))


def _join_prompt(*parts: str) -> str:
    """Join non-empty prompt fragments with comma separation."""
    cleaned = [part.strip().strip(",") for part in parts if part and part.strip()]
    return ", ".join(cleaned)


def extra_mode_value(settings: dict[str, Any] | None) -> str:
    """Return a normalized extra mode, migrating the old override_extra flag."""
    raw = settings if isinstance(settings, dict) else {}
    mode = _as_text(raw.get("extra_mode")).lower().replace("_", " ")
    aliases = {
        "pass through": "pass through",
        "passthrough": "pass through",
        "override": "override",
        "append": "append",
    }
    if mode in aliases:
        return aliases[mode]
    if _as_bool(raw.get("override_extra")):
        return "override"
    return "pass through"


def resolve_extra_text(mode: str, base_extra: str, stage_extra: str) -> str:
    """Apply pass-through, override, or append to extra prompt text."""
    chosen = extra_mode_value({"extra_mode": mode})
    if chosen == "override":
        return _as_text(stage_extra)
    if chosen == "append":
        return _join_prompt(base_extra, stage_extra)
    return _as_text(base_extra)


def _as_int(value: Any, default: int = 0) -> int:
    """Coerce a widget value to int."""
    if isinstance(value, bool) or value is None or value == "":
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _tile_dim(value: float) -> int:
    """Clamp a tile edge to a usable pixel size."""
    return max(64, int(round(float(value))))


def image_pixel_size(image: Any) -> tuple[int, int] | None:
    """Return width and height for a Comfy IMAGE tensor when available."""
    shape = getattr(image, "shape", None)
    if shape is None or len(shape) < 3:
        return None
    return int(shape[2]), int(shape[1])


def normalize_pixel_multiple(value: Any, default: int = PIXEL_MULTIPLE) -> int:
    """Coerce a widget value to one of the supported pixel multiples."""
    multiple = _as_int(value, default)
    if str(multiple) in PIXEL_MULTIPLE_CHOICES:
        return multiple
    return default


def snap_multiple(value: float, multiple: int = PIXEL_MULTIPLE, minimum: int = 64) -> int:
    """Snap a pixel size to a multiple, keeping a usable minimum."""
    pixel_multiple = max(1, int(multiple) or PIXEL_MULTIPLE)
    snapped = int(math.floor(float(value) / pixel_multiple + 0.5) * pixel_multiple)
    return max(minimum, snapped)


def parse_ratio(value: Any) -> tuple[int, int]:
    """Parse a ratio string such as 2:3 into width and height parts."""
    text = _as_text(value).replace("/", ":")
    parts = [part.strip() for part in text.split(":") if part.strip()]
    if len(parts) != 2:
        return 2, 3
    try:
        width_part = max(1, int(parts[0]))
        height_part = max(1, int(parts[1]))
    except ValueError:
        return 2, 3
    return width_part, height_part


def megapixels_of(width: int, height: int) -> float:
    """Return megapixels for a pixel size, using 1 MP = 1,000,000 pixels."""
    return (max(1, int(width)) * max(1, int(height))) / MP_PIXELS


def ratio_is_exact(width: int, height: int, ratio: str) -> bool:
    """Return True when width:height matches the requested ratio exactly."""
    ratio_w, ratio_h = parse_ratio(ratio)
    return int(width) * ratio_h == int(height) * ratio_w


def closest_ratio(width: int, height: int) -> str:
    """Return the catalog ratio closest to a pixel size."""
    actual = max(1, int(width)) / max(1, int(height))
    best = DEFAULT_RATIO
    best_error = float("inf")
    for choice in RATIO_CHOICES:
        ratio_w, ratio_h = parse_ratio(choice)
        error = abs(actual / (ratio_w / ratio_h) - 1.0)
        if error < best_error:
            best = choice
            best_error = error
    return best


def resolve_mp_size(
    megapixels: float,
    ratio: str,
    multiple: Any = PIXEL_MULTIPLE,
) -> tuple[int, int, bool]:
    """Return a snapped size near the requested megapixels and ratio."""
    pixel_multiple = normalize_pixel_multiple(multiple)
    ratio_w, ratio_h = parse_ratio(ratio)
    target = max(0.05, _as_float(megapixels, DEFAULT_MEGAPIXELS)) * MP_PIXELS
    ideal_w = math.sqrt(target * ratio_w / ratio_h)
    ideal_h = math.sqrt(target * ratio_h / ratio_w)
    width = snap_multiple(ideal_w, pixel_multiple)
    height = snap_multiple(ideal_h, pixel_multiple)
    return width, height, ratio_is_exact(width, height, ratio)


def resolve_generation_size(
    mode: str = "pixels",
    width: int = DEFAULT_BASE_WIDTH,
    height: int = DEFAULT_BASE_HEIGHT,
    upscale_by: float = DEFAULT_UPSCALE_BY,
    megapixels: float = DEFAULT_MEGAPIXELS,
    ratio: str = DEFAULT_RATIO,
    upscale_megapixels: float = DEFAULT_UPSCALE_MEGAPIXELS,
    multiple: Any = PIXEL_MULTIPLE,
) -> tuple[int, int, float]:
    """Resolve base width, base height, and upscale factor from either input mode."""
    pixel_multiple = normalize_pixel_multiple(multiple)
    chosen_mode = _as_text(mode).lower() or "pixels"
    if chosen_mode == "megapixels":
        base_width, base_height, _exact = resolve_mp_size(megapixels, ratio, pixel_multiple)
        up_width, up_height, _up_exact = resolve_mp_size(upscale_megapixels, ratio, pixel_multiple)
        scale = math.sqrt((up_width * up_height) / max(1, base_width * base_height))
        if scale <= 0:
            scale = DEFAULT_UPSCALE_BY
        return base_width, base_height, scale
    base_width = snap_multiple(_as_int(width, DEFAULT_BASE_WIDTH), pixel_multiple)
    base_height = snap_multiple(_as_int(height, DEFAULT_BASE_HEIGHT), pixel_multiple)
    scale = _as_float(upscale_by, DEFAULT_UPSCALE_BY)
    if scale <= 0:
        scale = DEFAULT_UPSCALE_BY
    return base_width, base_height, scale


def resolution_table(multiple: Any = PIXEL_MULTIPLE) -> dict[str, Any]:
    """Build the megapixel-by-ratio reference table used by the frontend."""
    pixel_multiple = normalize_pixel_multiple(multiple)
    rows = []
    for megapixels in TABLE_MEGAPIXELS:
        cells = []
        for ratio in RATIO_CHOICES:
            width, height, exact = resolve_mp_size(megapixels, ratio, pixel_multiple)
            cells.append(
                {
                    "ratio": ratio,
                    "width": width,
                    "height": height,
                    "exact": exact,
                    "megapixels": round(megapixels_of(width, height), 3),
                }
            )
        rows.append({"megapixels": megapixels, "cells": cells})
    return {
        "multiple": pixel_multiple,
        "mp_pixels": MP_PIXELS,
        "megapixels": list(TABLE_MEGAPIXELS),
        "ratios": list(RATIO_CHOICES),
        "rows": rows,
    }


def resolve_tile_size(
    tile_mode: str,
    base_width: int,
    base_height: int,
    upscale_by: float = 1.0,
    image: Any = None,
) -> tuple[int, int]:
    """Resolve tile width and height from the selected tiling mode."""
    mode = _as_text(tile_mode).lower()
    width = max(1, _as_int(base_width, DEFAULT_BASE_WIDTH))
    height = max(1, _as_int(base_height, DEFAULT_BASE_HEIGHT))
    source = image_pixel_size(image)
    source_width, source_height = source if source else (width, height)
    scale = _as_float(upscale_by, 1.0)
    if scale <= 0:
        scale = 1.0
    if mode in {"upscaled resolution", "upscaled", "one tile"}:
        return _tile_dim(source_width * scale), _tile_dim(source_height * scale)
    if mode in {"1024", "1024x1024"}:
        return 1024, 1024
    return _tile_dim(width), _tile_dim(height)


def strength_values(stage: str, strength: str) -> tuple[int, float]:
    """Map a stage and strength label to steps and denoise."""
    chosen_stage = _as_text(stage) or "image"
    chosen_strength = _as_text(strength) or "medium"
    presets = STRENGTH_PRESETS.get(chosen_stage) or STRENGTH_PRESETS["image"]
    return presets.get(chosen_strength) or presets["medium"]


def empty_stage_settings(stage: str = "image") -> dict[str, Any]:
    """Return default stage settings."""
    steps, denoise = strength_values(stage, "medium")
    return {
        "stage": stage if stage in STAGE_CHOICES else "image",
        "enabled": True,
        "strength": "medium",
        "steps": steps,
        "denoise": denoise,
        "override_char_weight": False,
        "char_weight": 1.0,
        "override_clothing_weight": False,
        "clothing_weight": 1.0,
        "override_checkpoint": False,
        "checkpoint": "",
        "override_substrate": False,
        "substrate": "",
        "extra_mode": "pass through",
        "extra": "",
        "override_style": False,
        "style_selection": "[]",
        "override_style_prompt": False,
        "style_prompt": "",
        "override_cfg": False,
        "cfg": default_stage_cfg(stage if stage in STAGE_CHOICES else "image"),
    }


def normalize_stage_settings(settings: dict[str, Any] | None) -> dict[str, Any]:
    """Fill missing stage-setting keys from defaults."""
    raw = settings if isinstance(settings, dict) else {}
    stage = _as_text(raw.get("stage")) or "image"
    if stage not in STAGE_CHOICES:
        stage = "image"
    normalized = empty_stage_settings(stage)
    strength = _as_text(raw.get("strength")) or "medium"
    if strength not in STRENGTH_CHOICES:
        strength = "medium"
    steps, denoise = strength_values(stage, strength)
    normalized.update(
        {
            "stage": stage,
            "enabled": _as_bool(raw.get("enabled"), True),
            "strength": strength,
            "steps": int(raw.get("steps") or steps),
            "denoise": _as_float(raw.get("denoise"), denoise),
            "override_char_weight": _as_bool(raw.get("override_char_weight")),
            "char_weight": _as_float(raw.get("char_weight"), 1.0),
            "override_clothing_weight": _as_bool(raw.get("override_clothing_weight")),
            "clothing_weight": _as_float(raw.get("clothing_weight"), 1.0),
            "override_checkpoint": _as_bool(raw.get("override_checkpoint")),
            "checkpoint": _as_text(raw.get("checkpoint")),
            "override_substrate": _as_bool(raw.get("override_substrate")),
            "substrate": _as_text(raw.get("substrate")),
            "extra_mode": extra_mode_value(raw),
            "extra": raw.get("extra") if isinstance(raw.get("extra"), str) else _as_text(raw.get("extra")),
            "override_style": _as_bool(raw.get("override_style")),
            "style_selection": _as_text(raw.get("style_selection")) or "[]",
            "override_style_prompt": _as_bool(raw.get("override_style_prompt")),
            "style_prompt": _as_text(raw.get("style_prompt")),
            "override_cfg": _as_bool(raw.get("override_cfg")),
            "cfg": _as_float(raw.get("cfg"), default_stage_cfg(stage)),
        }
    )
    return normalized


def scale_lora_weights(
    stack: dict[str, Any] | None,
    character_weight: float = -1.0,
    clothing_weight: float = -1.0,
) -> dict[str, Any]:
    """Override character and clothing LoRA weights when a value is zero or higher."""
    normalized = normalize_lora_stack(stack if stack is not None else empty_lora_stack())
    char = _as_float(character_weight, -1.0)
    clothing = _as_float(clothing_weight, -1.0)
    if char < 0 and clothing < 0:
        return normalized
    entries = []
    for entry in normalized["entries"]:
        item = dict(entry)
        source = _as_text(item.get("source"))
        if source == "character" and char >= 0:
            item["model_weight"] = char
            item["clip_weight"] = char
        elif source == "clothing" and clothing >= 0:
            item["model_weight"] = clothing
            item["clip_weight"] = clothing
        item["tag"] = format_lora_tag(
            _as_text(item.get("name")),
            float(item.get("model_weight") or 1.0),
            float(item.get("clip_weight") if item.get("clip_weight") is not None else item.get("model_weight") or 1.0),
        )
        entries.append(item)
    return {"entries": entries}


def resolve_stage_values(
    settings: dict[str, Any] | None,
    base_checkpoint: str = "",
    base_substrate_card: dict[str, Any] | None = None,
    base_style_selection: dict[str, Any] | None = None,
    base_style_prompt_card: dict[str, Any] | None = None,
    base_parts: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Apply stage overrides onto the shared base configuration."""
    resolved = normalize_stage_settings(settings)
    parts = base_parts if isinstance(base_parts, dict) else {}
    checkpoint = resolved["checkpoint"] if resolved["override_checkpoint"] and resolved["checkpoint"] else _as_text(base_checkpoint)
    substrate_card = base_substrate_card if isinstance(base_substrate_card, dict) else None
    if resolved["override_substrate"]:
        substrate_card = load_substrate_card_choice(resolved["substrate"])
    style_selection = base_style_selection if isinstance(base_style_selection, dict) else {"entries": []}
    if resolved["override_style"]:
        style_selection = resolve_style_selection(resolved["style_selection"])
    style_prompt_card = (
        base_style_prompt_card if isinstance(base_style_prompt_card, dict) else empty_style_prompt_card()
    )
    if resolved["override_style_prompt"]:
        style_prompt_card = load_style_prompt_card_choice(resolved["style_prompt"])
    extra = resolve_extra_text(resolved["extra_mode"], _as_text(parts.get("extra")), resolved["extra"])
    character_weight = resolved["char_weight"] if resolved["override_char_weight"] else -1.0
    clothing_weight = resolved["clothing_weight"] if resolved["override_clothing_weight"] else -1.0
    return {
        "checkpoint": checkpoint,
        "substrate_card": substrate_card,
        "style_selection": style_selection,
        "style_prompt_card": style_prompt_card,
        "extra": extra,
        "character_weight": character_weight,
        "clothing_weight": clothing_weight,
        "enabled": resolved["enabled"],
        "steps": resolved["steps"],
        "denoise": resolved["denoise"],
        "settings": resolved,
    }


class Seed:
    """Shared seed for samplers, upscalers, and detailers."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "seed": ("INT", {"default": 0, "min": 0, "max": 0xFFFFFFFFFFFFFFFF, "control_after_generate": True}),
            },
        }

    RETURN_TYPES = ("INT",)
    RETURN_NAMES = ("seed",)
    FUNCTION = "value"
    CATEGORY = "ArtsyStages/Stages"

    def value(self, seed: int) -> tuple[int]:
        return (int(seed),)


class BaseResolution:
    """Shared base resolution and upscale factor for latents, tiles, and Ultimate SD Upscale."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "mode": (list(RESOLUTION_MODE_CHOICES), {"default": "pixels"}),
                "width": ("INT", {"default": DEFAULT_BASE_WIDTH, "min": 64, "max": 8192, "step": PIXEL_MULTIPLE}),
                "height": ("INT", {"default": DEFAULT_BASE_HEIGHT, "min": 64, "max": 8192, "step": PIXEL_MULTIPLE}),
                "upscale_by": ("FLOAT", {"default": DEFAULT_UPSCALE_BY, "min": 0.05, "max": 8.0, "step": 0.05}),
                "megapixels": ("FLOAT", {"default": DEFAULT_MEGAPIXELS, "min": 0.05, "max": 16.0, "step": 0.05}),
                "ratio": (list(RATIO_CHOICES), {"default": DEFAULT_RATIO}),
                "upscale_megapixels": (
                    "FLOAT",
                    {"default": DEFAULT_UPSCALE_MEGAPIXELS, "min": 0.05, "max": 32.0, "step": 0.05},
                ),
                "multiple": (list(PIXEL_MULTIPLE_CHOICES), {"default": str(PIXEL_MULTIPLE)}),
            },
        }

    RETURN_TYPES = ("INT", "INT", "FLOAT")
    RETURN_NAMES = ("width", "height", "upscale_by")
    FUNCTION = "value"
    CATEGORY = "ArtsyStages/Stages"

    def value(
        self,
        mode: str = "pixels",
        width: int = DEFAULT_BASE_WIDTH,
        height: int = DEFAULT_BASE_HEIGHT,
        upscale_by: float = DEFAULT_UPSCALE_BY,
        megapixels: float = DEFAULT_MEGAPIXELS,
        ratio: str = DEFAULT_RATIO,
        upscale_megapixels: float = DEFAULT_UPSCALE_MEGAPIXELS,
        multiple: str = str(PIXEL_MULTIPLE),
    ) -> tuple[int, int, float]:
        return resolve_generation_size(
            mode=mode,
            width=width,
            height=height,
            upscale_by=upscale_by,
            megapixels=megapixels,
            ratio=ratio,
            upscale_megapixels=upscale_megapixels,
            multiple=multiple,
        )


class ResolveTileSize:
    """Choose tile width and height for Ultimate SD Upscale stages."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "tile_mode": (list(TILE_MODE_CHOICES), {"default": "1024"}),
                "base_width": ("INT", {"forceInput": True}),
                "base_height": ("INT", {"forceInput": True}),
                "upscale_by": ("FLOAT", {"default": 1.0, "min": 0.05, "max": 8.0, "step": 0.05}),
            },
            "optional": {
                "image": ("IMAGE",),
            },
        }

    RETURN_TYPES = ("INT", "INT")
    RETURN_NAMES = ("tile_width", "tile_height")
    FUNCTION = "resolve"
    CATEGORY = "ArtsyStages/Stages"

    def resolve(
        self,
        tile_mode: str = "1024",
        base_width: int = DEFAULT_BASE_WIDTH,
        base_height: int = DEFAULT_BASE_HEIGHT,
        upscale_by: float = 1.0,
        image: Any = None,
    ) -> tuple[int, int]:
        scale = _as_float(upscale_by, 1.0)
        if scale <= 0:
            scale = 1.0
        tile_width, tile_height = resolve_tile_size(
            tile_mode,
            base_width,
            base_height,
            upscale_by=scale,
            image=image,
        )
        return (tile_width, tile_height)


class SelectCheckpoint:
    """Choose the shared base checkpoint used when a stage does not override it."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        choices = checkpoint_choices()
        return {
            "required": {
                "ckpt_name": (choices, {"default": choices[0]}),
            },
        }

    RETURN_TYPES = ("*",)
    RETURN_NAMES = ("checkpoint",)
    FUNCTION = "select"
    CATEGORY = "ArtsyStages/Stages"

    def select(self, ckpt_name: str) -> tuple[str]:
        return (_as_text(ckpt_name),)


class StageSettings:
    """Per-stage overrides for weights, checkpoint, substrate, extra prompt, style LoRAs, and style prompt."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        choices = checkpoint_choices()
        return {
            "required": {
                "stage": (list(STAGE_CHOICES), {"default": "image"}),
                "override_char_weight": ("BOOLEAN", {"default": False}),
                "char_weight": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 2.0, "step": 0.05}),
                "override_clothing_weight": ("BOOLEAN", {"default": False}),
                "clothing_weight": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 2.0, "step": 0.05}),
                "override_checkpoint": ("BOOLEAN", {"default": False}),
                "checkpoint": (choices, {"default": choices[0]}),
                "override_substrate": ("BOOLEAN", {"default": False}),
                "substrate": ("STRING", {"default": "", "multiline": False}),
                "extra_mode": (list(EXTRA_MODE_CHOICES), {"default": "pass through"}),
                "extra": ("STRING", {"default": "", "multiline": True}),
                "override_style": ("BOOLEAN", {"default": False}),
                "style_selection": ("STRING", {"default": "[]", "multiline": False}),
                "override_style_prompt": ("BOOLEAN", {"default": False}),
                "style_prompt": ("STRING", {"default": "", "multiline": False}),
                "override_cfg": ("BOOLEAN", {"default": False}),
                "cfg": ("FLOAT", {"default": 3.0, "min": 0.0, "max": 30.0, "step": 0.5}),
            },
        }

    RETURN_TYPES = ("STAGE_SETTINGS",)
    RETURN_NAMES = ("settings",)
    FUNCTION = "build"
    CATEGORY = "ArtsyStages/Stages"

    def build(
        self,
        stage: str = "image",
        override_char_weight: bool = False,
        char_weight: float = 1.0,
        override_clothing_weight: bool = False,
        clothing_weight: float = 1.0,
        override_checkpoint: bool = False,
        checkpoint: str = "",
        override_substrate: bool = False,
        substrate: str = "",
        extra_mode: str = "pass through",
        extra: str = "",
        override_style: bool = False,
        style_selection: str = "[]",
        override_style_prompt: bool = False,
        style_prompt: str = "",
        override_cfg: bool = False,
        cfg: float = 3.0,
    ) -> tuple[dict[str, Any]]:
        settings = normalize_stage_settings(
            {
                "stage": stage,
                "override_char_weight": override_char_weight,
                "char_weight": char_weight,
                "override_clothing_weight": override_clothing_weight,
                "clothing_weight": clothing_weight,
                "override_checkpoint": override_checkpoint,
                "checkpoint": checkpoint,
                "override_substrate": override_substrate,
                "substrate": substrate,
                "extra_mode": extra_mode,
                "extra": extra,
                "override_style": override_style,
                "style_selection": style_selection,
                "override_style_prompt": override_style_prompt,
                "style_prompt": style_prompt,
                "override_cfg": override_cfg,
                "cfg": cfg,
            }
        )
        return (settings,)

    @classmethod
    def VALIDATE_INPUTS(
        cls,
        override_substrate: bool = False,
        substrate: str = "",
        override_style: bool = False,
        style_selection: str = "[]",
        override_style_prompt: bool = False,
        style_prompt: str = "",
        **_kwargs: Any,
    ) -> bool | str:
        if override_substrate and not is_none_substrate_choice(substrate):
            try:
                resolve_style_card_path("substrate", substrate)
            except (OSError, ValueError) as exc:
                return str(exc)
        if override_style:
            try:
                resolve_style_selection(style_selection)
            except (OSError, ValueError) as exc:
                return str(exc)
        if override_style_prompt and _as_text(style_prompt):
            try:
                resolve_scene_card_path("style_prompt", style_prompt)
            except (OSError, ValueError) as exc:
                return str(exc)
        return True


class ResolveStage:
    """Apply one stage's overrides onto the shared cards, prompt text, and checkpoint."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "settings": ("STAGE_SETTINGS",),
            },
            "optional": {
                "base_checkpoint": ("STRING", {"forceInput": True}),
                "base_substrate_card": ("SUBSTRATE_CARD",),
                "base_style_selection": ("STYLE_SELECTION",),
                "base_parts": ("PROMPT_PARTS",),
                "base_style_prompt_card": ("STYLE_PROMPT_CARD",),
            },
        }

    RETURN_TYPES = ("*", "SUBSTRATE_CARD", "STYLE_SELECTION", "STRING", "FLOAT", "FLOAT", "STYLE_PROMPT_CARD")
    RETURN_NAMES = (
        "checkpoint",
        "substrate_card",
        "style_selection",
        "extra",
        "character_weight",
        "clothing_weight",
        "style_prompt_card",
    )
    FUNCTION = "resolve"
    CATEGORY = "ArtsyStages/Stages"

    def resolve(
        self,
        settings: dict[str, Any],
        base_checkpoint: str = "",
        base_substrate_card: dict[str, Any] | None = None,
        base_style_selection: dict[str, Any] | None = None,
        base_parts: dict[str, Any] | None = None,
        base_style_prompt_card: dict[str, Any] | None = None,
    ) -> tuple[str, dict[str, Any] | None, dict[str, Any], str, float, float, dict[str, Any]]:
        resolved = resolve_stage_values(
            settings,
            base_checkpoint=base_checkpoint,
            base_substrate_card=base_substrate_card,
            base_style_selection=base_style_selection,
            base_style_prompt_card=base_style_prompt_card,
            base_parts=base_parts,
        )
        return (
            resolved["checkpoint"],
            resolved["substrate_card"],
            resolved["style_selection"],
            resolved["extra"],
            float(resolved["character_weight"]),
            float(resolved["clothing_weight"]),
            resolved["style_prompt_card"],
        )


class StageControl:
    """Compact enable and strength controls meant to sit next to Review Image."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "enabled": ("BOOLEAN", {"default": True}),
                "strength": (list(STRENGTH_CHOICES), {"default": "medium"}),
            },
        }

    RETURN_TYPES = ("BOOLEAN", "STRING")
    RETURN_NAMES = ("enabled", "strength")
    FUNCTION = "build"
    CATEGORY = "ArtsyStages/Stages"

    def build(self, enabled: bool = True, strength: str = "medium") -> tuple[bool, str]:
        chosen_strength = _as_text(strength) or "medium"
        if chosen_strength not in STRENGTH_CHOICES:
            chosen_strength = "medium"
        return (_as_bool(enabled, True), chosen_strength)


class ApplyStageStrength:
    """Translate a stage strength label into steps, denoise, and stamped settings."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "settings": ("STAGE_SETTINGS",),
                "enabled": ("BOOLEAN", {"forceInput": True}),
                "strength": ("STRING", {"forceInput": True, "default": "medium"}),
            },
        }

    RETURN_TYPES = ("STAGE_SETTINGS", "INT", "FLOAT")
    RETURN_NAMES = ("settings", "steps", "denoise")
    FUNCTION = "apply"
    CATEGORY = "ArtsyStages/Stages"

    def apply(
        self,
        settings: dict[str, Any],
        enabled: bool = True,
        strength: str = "medium",
    ) -> tuple[dict[str, Any], int, float]:
        resolved = normalize_stage_settings(settings)
        chosen_strength = _as_text(strength) or "medium"
        if chosen_strength not in STRENGTH_CHOICES:
            chosen_strength = "medium"
        steps, denoise = strength_values(resolved["stage"], chosen_strength)
        resolved["enabled"] = _as_bool(enabled, True)
        resolved["strength"] = chosen_strength
        resolved["steps"] = steps
        resolved["denoise"] = denoise
        return (resolved, steps, denoise)


class StageToggle:
    """On/off switch for a stage that needs no other settings."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "enabled": ("BOOLEAN", {"default": True}),
            },
        }

    RETURN_TYPES = ("BOOLEAN",)
    RETURN_NAMES = ("enabled",)
    FUNCTION = "value"
    CATEGORY = "ArtsyStages/Stages"

    def value(self, enabled: bool = True) -> tuple[bool]:
        return (_as_bool(enabled, True),)


class PickImage:
    """Choose between two images, for example face output versus sampler output."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "use_primary": ("BOOLEAN", {"default": True}),
            },
            "optional": {
                "primary": ("IMAGE",),
                "fallback": ("IMAGE",),
            },
        }

    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("image",)
    FUNCTION = "pick"
    CATEGORY = "ArtsyStages/Stages"

    def pick(
        self,
        use_primary: bool = True,
        primary: Any = None,
        fallback: Any = None,
    ) -> tuple[Any]:
        if _as_bool(use_primary, True):
            if primary is not None:
                return (primary,)
            if fallback is not None:
                return (fallback,)
        elif fallback is not None:
            return (fallback,)
        elif primary is not None:
            return (primary,)
        raise ValueError("Pick Image needs at least one connected image input.")


class EyeDetailSettings:
    """Eye-detailer settings: checkpoint, optional LoRAs, and an eye-color prompt."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        checkpoints = checkpoint_choices()
        loras = lora_choices()
        return {
            "required": {
                "enabled": ("BOOLEAN", {"forceInput": True}),
                "strength": ("STRING", {"forceInput": True, "default": "medium"}),
                "checkpoint": (checkpoints, {"default": checkpoints[0]}),
                "lora_1": (loras, {"default": loras[0]}),
                "weight_1": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 2.0, "step": 0.05}),
                "lora_2": (loras, {"default": loras[0]}),
                "weight_2": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 2.0, "step": 0.05}),
                "prompt": ("STRING", {"default": DEFAULT_EYE_PROMPT, "multiline": True}),
            },
            "optional": {
                "character_card": ("CHARACTER_CARD",),
                "parts": ("PROMPT_PARTS",),
            },
        }

    RETURN_TYPES = ("INT", "FLOAT", "*", "LORA_STACK", "STRING")
    RETURN_NAMES = ("steps", "denoise", "checkpoint", "loras", "prompt")
    FUNCTION = "build"
    CATEGORY = "ArtsyStages/Stages"

    def build(
        self,
        enabled: bool = True,
        strength: str = "medium",
        checkpoint: str = "",
        lora_1: str = "",
        weight_1: float = 1.0,
        lora_2: str = "",
        weight_2: float = 1.0,
        prompt: str = DEFAULT_EYE_PROMPT,
        character_card: dict[str, Any] | None = None,
        parts: dict[str, Any] | None = None,
    ) -> tuple[int, float, str, dict[str, Any], str]:
        from .prompts import fill_eye_prompt

        chosen_strength = _as_text(strength) or "medium"
        if chosen_strength not in STRENGTH_CHOICES:
            chosen_strength = "medium"
        steps, denoise = strength_values("eye", chosen_strength)
        filled = fill_eye_prompt(prompt or DEFAULT_EYE_PROMPT, character_card=character_card, parts=parts)
        return (
            steps,
            denoise,
            _as_text(checkpoint),
            build_eye_lora_stack(lora_1, weight_1, lora_2, weight_2),
            filled,
        )


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_Seed": Seed,
    "ArtsyStages_BaseResolution": BaseResolution,
    "ArtsyStages_ResolveTileSize": ResolveTileSize,
    "ArtsyStages_SelectCheckpoint": SelectCheckpoint,
    "ArtsyStages_StageSettings": StageSettings,
    "ArtsyStages_StageControl": StageControl,
    "ArtsyStages_ApplyStageStrength": ApplyStageStrength,
    "ArtsyStages_ResolveStage": ResolveStage,
    "ArtsyStages_StageToggle": StageToggle,
    "ArtsyStages_PickImage": PickImage,
    "ArtsyStages_EyeDetailSettings": EyeDetailSettings,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_Seed": "Seed",
    "ArtsyStages_BaseResolution": "Resolution",
    "ArtsyStages_ResolveTileSize": "Resolve Tile Size",
    "ArtsyStages_SelectCheckpoint": "Select Checkpoint",
    "ArtsyStages_StageSettings": "Stage Settings",
    "ArtsyStages_StageControl": "Stage Control",
    "ArtsyStages_ApplyStageStrength": "Apply Stage Strength",
    "ArtsyStages_ResolveStage": "Resolve Stage",
    "ArtsyStages_StageToggle": "Stage Toggle",
    "ArtsyStages_PickImage": "Pick Image",
    "ArtsyStages_EyeDetailSettings": "Eye Detail Settings",
}
