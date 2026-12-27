"""Upscale backend selection, resolution, and image merge helpers."""

from __future__ import annotations

import re
from typing import Any

from .loras import strip_lora_tags
from .prompts import _card_prompt, _cleanup_prompt, build_prompt_parts, fill_base_prompt
from .stages import (
    DEFAULT_UPSCALE_BY,
    PIXEL_MULTIPLE,
    STRENGTH_CHOICES,
    _as_bool,
    _as_float,
    _as_int,
    _as_text,
    snap_multiple,
)

EMBEDDING_RE = re.compile(r"\bembedding:[^\s,]+", re.IGNORECASE)

UPSCALE_BACKEND_CHOICES: tuple[str, ...] = (
    "illustrious",
    "krea_2",
    "krea_2_turbo",
    "minimax_h3_image",
    "moss",
    "flux_dev",
    "flux_2_dev",
    "flux_2_klein_9b",
)

UPSCALE_BACKEND_LABELS: dict[str, str] = {
    "illustrious": "Illustrious",
    "krea_2": "Krea 2",
    "krea_2_turbo": "Krea 2 Turbo",
    "minimax_h3_image": "MiniMax H3 Image",
    "moss": "MOSS",
    "flux_dev": "Flux Dev",
    "flux_2_dev": "Flux 2 Dev",
    "flux_2_klein_9b": "Flux 2 Klein 9B",
}

UPSCALE_BACKEND_RECIPE: dict[str, str] = {
    "krea_2": "ukrea",
    "krea_2_turbo": "ukreat",
    "minimax_h3_image": "uh3",
    "moss": "umoss",
    "flux_dev": "uflux",
    "flux_2_dev": "uflux2",
    "flux_2_klein_9b": "uklein",
}

BACKEND_COMBO = tuple(UPSCALE_BACKEND_LABELS[b] for b in UPSCALE_BACKEND_CHOICES)
_LABEL_TO_ID = {label: key for key, label in UPSCALE_BACKEND_LABELS.items()}

FLAG_NAMES = (
    "group_illustrious",
    "group_krea_2",
    "group_krea_2_turbo",
    "group_h3_image",
    "group_moss",
    "group_flux_dev",
    "group_flux_2_dev",
    "group_flux_2_klein",
)


def normalize_backend(value: Any) -> str:
    """Map a combo label or id to a backend id."""
    text = _as_text(value)
    if text in UPSCALE_BACKEND_CHOICES:
        return text
    if text in _LABEL_TO_ID:
        return _LABEL_TO_ID[text]
    return "illustrious"


def backend_label(value: Any) -> str:
    """Return the display label for a backend id or combo value."""
    return UPSCALE_BACKEND_LABELS[normalize_backend(value)]


def backend_recipe_token(value: Any) -> str:
    """Return a compact filename token for a non-illustrious backend."""
    return UPSCALE_BACKEND_RECIPE.get(normalize_backend(value), "")


def backend_group_enabled(enabled: bool, backend: str, target: str) -> bool:
    """Return whether a workflow group for ``target`` should be active."""
    if not _as_bool(enabled, True):
        return False
    return normalize_backend(backend) == normalize_backend(target)


def backend_group_flags(enabled: bool, backend: str) -> tuple[bool, ...]:
    """Return group-enable flags in UPSCALE_BACKEND_CHOICES order."""
    return tuple(backend_group_enabled(enabled, backend, key) for key in UPSCALE_BACKEND_CHOICES)


class UpscaleBackendControl:
    """Upscale enable, illustrious strength, and backend choice."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "enabled": ("BOOLEAN", {"default": True}),
                "strength": (list(STRENGTH_CHOICES), {"default": "medium"}),
                "backend": (list(BACKEND_COMBO), {"default": UPSCALE_BACKEND_LABELS["illustrious"]}),
            },
        }

    RETURN_TYPES = ("BOOLEAN", "STRING", "STRING")
    RETURN_NAMES = ("enabled", "strength", "backend")
    FUNCTION = "build"
    CATEGORY = "ArtsyStages/Stages"

    def build(
        self,
        enabled: bool = True,
        strength: str = "medium",
        backend: str = UPSCALE_BACKEND_LABELS["illustrious"],
    ) -> tuple[bool, str, str]:
        chosen_strength = _as_text(strength) or "medium"
        if chosen_strength not in STRENGTH_CHOICES:
            chosen_strength = "medium"
        return (_as_bool(enabled, True), chosen_strength, normalize_backend(backend))


class UpscaleBackendFlags:
    """Turn upscale enable + backend into per-group bypass booleans."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "enabled": ("BOOLEAN", {"forceInput": True}),
                "backend": ("STRING", {"forceInput": True}),
            },
        }

    RETURN_TYPES = ("BOOLEAN",) * len(FLAG_NAMES)
    RETURN_NAMES = FLAG_NAMES
    FUNCTION = "resolve"
    CATEGORY = "ArtsyStages/Stages"

    def resolve(self, enabled: bool = True, backend: str = "illustrious") -> tuple[bool, ...]:
        return backend_group_flags(enabled, backend)


class ResolveUpscaleTargetSize:
    """Target width and height from base pixels and upscale factor."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "base_width": ("INT", {"forceInput": True}),
                "base_height": ("INT", {"forceInput": True}),
                "upscale_by": ("FLOAT", {"default": DEFAULT_UPSCALE_BY, "min": 0.05, "max": 8.0, "step": 0.05}),
            },
        }

    RETURN_TYPES = ("INT", "INT")
    RETURN_NAMES = ("width", "height")
    FUNCTION = "resolve"
    CATEGORY = "ArtsyStages/Stages"

    def resolve(self, base_width: int, base_height: int, upscale_by: float = DEFAULT_UPSCALE_BY) -> tuple[int, int]:
        scale = _as_float(upscale_by, DEFAULT_UPSCALE_BY)
        if scale <= 0:
            scale = DEFAULT_UPSCALE_BY
        width = snap_multiple(_as_int(base_width, 832) * scale, PIXEL_MULTIPLE)
        height = snap_multiple(_as_int(base_height, 1216) * scale, PIXEL_MULTIPLE)
        return (width, height)


class PickUpscaleImage:
    """Select the image from the active upscale backend branch."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "backend": ("STRING", {"forceInput": True}),
            },
            "optional": {
                "illustrious": ("IMAGE",),
                "krea_2": ("IMAGE",),
                "krea_2_turbo": ("IMAGE",),
                "minimax_h3_image": ("IMAGE",),
                "moss": ("IMAGE",),
                "flux_dev": ("IMAGE",),
                "flux_2_dev": ("IMAGE",),
                "flux_2_klein_9b": ("IMAGE",),
            },
        }

    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("image",)
    FUNCTION = "pick"
    CATEGORY = "ArtsyStages/Stages"

    def pick(self, backend: str, **images: Any) -> tuple[Any]:
        key = normalize_backend(backend)
        image = images.get(key)
        if image is None:
            label = UPSCALE_BACKEND_LABELS.get(key, key)
            raise ValueError(f"No upscale image wired for backend: {label}")
        return (image,)


def sanitize_backend_upscale_prompt(text: str) -> str:
    """Drop Illustrious LoRA tags and embeddings from a prompt used by other backends."""
    cleaned = strip_lora_tags(text or "")
    cleaned = EMBEDDING_RE.sub(" ", cleaned)
    return _cleanup_prompt(cleaned)


class ResolveBackendUpscalePrompt:
    """Fill the image base prompt for non-Illustrious upscale backends."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "card": ("BASE_PROMPT_CARD",),
            },
            "optional": {
                "scene": ("SCENE",),
                "character_card": ("CHARACTER_CARD",),
                "substrate_card": ("SUBSTRATE_CARD",),
                "style_selection": ("STYLE_SELECTION",),
                "parts": ("PROMPT_PARTS",),
                "extra": ("STRING", {"forceInput": True}),
                "style_prompt_card": ("STYLE_PROMPT_CARD",),
            },
        }

    RETURN_TYPES = ("STRING", "STRING")
    RETURN_NAMES = ("prompt", "missing")
    FUNCTION = "resolve"
    CATEGORY = "ArtsyStages/Stages"

    def resolve(
        self,
        card: dict[str, Any],
        scene: dict[str, Any] | None = None,
        character_card: dict[str, Any] | None = None,
        substrate_card: dict[str, Any] | None = None,
        style_selection: dict[str, Any] | None = None,
        parts: dict[str, Any] | None = None,
        extra: str = "",
        style_prompt_card: dict[str, Any] | None = None,
    ) -> tuple[str, str]:
        built, _loras, _negative = build_prompt_parts(
            scene=scene,
            character_card=character_card,
            parts=parts,
            extra=extra or "",
            substrate_card=substrate_card,
            style_selection=style_selection,
            style_prompt_card=style_prompt_card,
        )
        prompt, missing = fill_base_prompt(_card_prompt(card, "Image"), built)
        return (sanitize_backend_upscale_prompt(prompt), ", ".join(missing))


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_UpscaleBackendControl": UpscaleBackendControl,
    "ArtsyStages_UpscaleBackendFlags": UpscaleBackendFlags,
    "ArtsyStages_ResolveUpscaleTargetSize": ResolveUpscaleTargetSize,
    "ArtsyStages_PickUpscaleImage": PickUpscaleImage,
    "ArtsyStages_ResolveBackendUpscalePrompt": ResolveBackendUpscalePrompt,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_UpscaleBackendControl": "Upscale Backend Control",
    "ArtsyStages_UpscaleBackendFlags": "Upscale Backend Flags",
    "ArtsyStages_ResolveUpscaleTargetSize": "Resolve Upscale Target Size",
    "ArtsyStages_PickUpscaleImage": "Pick Upscale Image",
    "ArtsyStages_ResolveBackendUpscalePrompt": "Resolve Backend Upscale Prompt",
}