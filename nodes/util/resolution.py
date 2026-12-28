"""Shared base resolution helpers and the Resolution node."""

from __future__ import annotations

import math
from typing import Any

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


def _as_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _as_int(value: Any, default: int = 0) -> int:
    if isinstance(value, bool) or value is None or value == "":
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _as_float(value: Any, default: float = 0.0) -> float:
    if isinstance(value, bool) or value is None or value == "":
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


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
    CATEGORY = "util"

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


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_BaseResolution": BaseResolution,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_BaseResolution": "Resolution",
}