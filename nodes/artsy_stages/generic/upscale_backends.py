"""Upscale backend selection, resolution, and image merge helpers."""

from __future__ import annotations

import re
from typing import Any

from .loras import strip_lora_tags
from .prompts import (
    _card_prompt,
    _cleanup_prompt,
    build_backend_upscale_prompt_parts,
    fill_base_prompt,
    merge_prompt_parts,
    parts_from_scene,
)
from ..shared.config import resolve_upscale_prompt_card_path
from .scene_cards import load_upscale_prompt_card
from .stages import STRENGTH_CHOICES, _as_bool, _as_float, _as_int, _as_text
from ...util.resolution import DEFAULT_UPSCALE_BY, PIXEL_MULTIPLE, snap_multiple

EMBEDDING_RE = re.compile(r"\bembedding:[^\s,]+", re.IGNORECASE)

UPSCALE_BACKEND_CHOICES: tuple[str, ...] = (
    "illustrious",
    "krea_2",
    "krea_2_turbo",
    "minimax_h3_image",
    "moss",
    "flux_dev",
    "flux_2_klein_9b",
    "flux_2_klein_base_9b",
    "flux_2_klein_4b",
    "flux_2_klein_base_4b",
)

UPSCALE_BACKEND_LABELS: dict[str, str] = {
    "illustrious": "Illustrious",
    "krea_2": "Krea 2",
    "krea_2_turbo": "Krea 2 Turbo",
    "minimax_h3_image": "MiniMax H3 Image",
    "moss": "MOSS",
    "flux_dev": "Flux Dev",
    "flux_2_klein_9b": "Flux 2 Klein 9B",
    "flux_2_klein_base_9b": "Flux 2 Klein Base 9B",
    "flux_2_klein_4b": "Flux 2 Klein 4B",
    "flux_2_klein_base_4b": "Flux 2 Klein Base 4B",
}

UPSCALE_BACKEND_RECIPE: dict[str, str] = {
    "krea_2": "ukrea",
    "krea_2_turbo": "ukreat",
    "minimax_h3_image": "uh3",
    "moss": "umoss",
    "flux_dev": "uflux",
    "flux_2_klein_9b": "uklein",
    "flux_2_klein_base_9b": "ukleinb",
    "flux_2_klein_4b": "uklein4",
    "flux_2_klein_base_4b": "uklein4b",
}

UPSCALE_BACKEND_CFG: dict[str, float] = {
    "illustrious": 3.0,
    "krea_2": 4.0,
    "krea_2_turbo": 1.0,
    "minimax_h3_image": 4.0,
    "moss": 5.0,
    "flux_dev": 3.5,
    "flux_2_klein_9b": 1.0,
    "flux_2_klein_base_9b": 4.0,
    "flux_2_klein_4b": 1.0,
    "flux_2_klein_base_4b": 4.0,
}

UPSCALE_BACKEND_CHECKPOINT: dict[str, str] = {
    "krea_2": "krea2/hyphoria_krea2_int8_convrot.safetensors",
    "krea_2_turbo": "krea2/krea2_turbo_fp8_scaled.safetensors",
    "minimax_h3_image": "minimax/minimax_h3_image_pruned_int8_convrot.safetensors",
    "moss": "moss/moss_image_sft_int8_convrot.safetensors",
    "flux_dev": "flux/flux_dev.safetensors",
    "flux_2_klein_9b": "flux/flux-2-klein-9b-fp8.safetensors",
    "flux_2_klein_base_9b": "flux/flux-2-klein-base-9b-fp8.safetensors",
    "flux_2_klein_4b": "flux/flux-2-klein-4b-fp8.safetensors",
    "flux_2_klein_base_4b": "flux/flux-2-klein-base-4b.safetensors",
}

UPSCALE_BACKEND_PROMPT_FILES: dict[str, str] = {
    "krea_2": "UPSCALE_KREA_2.yaml",
    "krea_2_turbo": "UPSCALE_KREA_2_TURBO.yaml",
    "minimax_h3_image": "UPSCALE_MINIMAX_H3_IMAGE.yaml",
    "moss": "UPSCALE_MOSS.yaml",
    "flux_dev": "UPSCALE_FLUX_DEV.yaml",
    "flux_2_klein_9b": "UPSCALE_FLUX_2_KLEIN_9B.yaml",
    "flux_2_klein_base_9b": "UPSCALE_FLUX_2_KLEIN_BASE_9B.yaml",
    "flux_2_klein_4b": "UPSCALE_FLUX_2_KLEIN_4B.yaml",
    "flux_2_klein_base_4b": "UPSCALE_FLUX_2_KLEIN_BASE_4B.yaml",
}

BACKEND_COMBO = tuple(UPSCALE_BACKEND_LABELS[b] for b in UPSCALE_BACKEND_CHOICES)
NON_ILLUSTRIOUS_BACKEND_COMBO = tuple(
    UPSCALE_BACKEND_LABELS[b] for b in UPSCALE_BACKEND_CHOICES if b != "illustrious"
)
_LABEL_TO_ID = {label: key for key, label in UPSCALE_BACKEND_LABELS.items()}
_BACKEND_ALIASES = {
    "Flux 2 Klein 4B Base": "flux_2_klein_base_4b",
}

FLAG_NAMES = (
    "group_illustrious",
    "group_krea_2",
    "group_krea_2_turbo",
    "group_h3_image",
    "group_moss",
    "group_flux_dev",
    "group_flux_2_klein",
    "group_flux_2_klein_base_9b",
    "group_flux_2_klein_4b",
    "group_flux_2_klein_base_4b",
)


def normalize_backend(value: Any) -> str:
    """Map a combo label or id to a backend id."""
    text = _as_text(value)
    if text in UPSCALE_BACKEND_CHOICES:
        return text
    if text in _LABEL_TO_ID:
        return _LABEL_TO_ID[text]
    if text in _BACKEND_ALIASES:
        return _BACKEND_ALIASES[text]
    return "illustrious"


def backend_label(value: Any) -> str:
    """Return the display label for a backend id or combo value."""
    return UPSCALE_BACKEND_LABELS[normalize_backend(value)]


def backend_recipe_token(value: Any) -> str:
    """Return a compact filename token for a non-illustrious backend."""
    return UPSCALE_BACKEND_RECIPE.get(normalize_backend(value), "")


def backend_cfg(value: Any) -> float:
    """Return the KSampler CFG used for an upscale backend branch."""
    return float(UPSCALE_BACKEND_CFG.get(normalize_backend(value), UPSCALE_BACKEND_CFG["illustrious"]))


def backend_checkpoint(value: Any) -> str:
    """Return the checkpoint filename used by a non-illustrious upscale backend."""
    return UPSCALE_BACKEND_CHECKPOINT.get(normalize_backend(value), "")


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
                "flux_2_klein_9b": ("IMAGE",),
                "flux_2_klein_base_9b": ("IMAGE",),
                "flux_2_klein_4b": ("IMAGE",),
                "flux_2_klein_base_4b": ("IMAGE",),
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


def load_backend_upscale_prompt_card(backend: Any) -> dict[str, Any]:
    """Load the base prompt card YAML mapped to a non-Illustrious upscale backend."""
    key = normalize_backend(backend)
    if key == "illustrious":
        raise ValueError("Illustrious upscale uses the main image base prompt, not backend upscale cards.")
    filename = UPSCALE_BACKEND_PROMPT_FILES.get(key)
    if not filename:
        raise ValueError(f"No upscale prompt card mapped for backend: {backend_label(key)}")
    return load_upscale_prompt_card(filename)


def resolve_backend_upscale_prompt_card(backend: Any, card: dict[str, Any] | None) -> dict[str, Any]:
    """Pick an override card or the default YAML for this backend."""
    key = normalize_backend(backend)
    if key == "illustrious":
        if isinstance(card, dict) and _as_text(card.get("prompt")):
            return card
        raise ValueError("Illustrious upscale requires an image base prompt card on the card input.")
    if isinstance(card, dict) and _as_text(card.get("prompt")):
        card_backend = _as_text(card.get("upscale_backend"))
        if not card_backend or normalize_backend(card_backend) == key:
            return card
    return load_backend_upscale_prompt_card(backend)


class LoadBackendUpscaleBasePromptCard:
    """Load the default base prompt card for a non-Illustrious upscale backend."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "backend": (list(NON_ILLUSTRIOUS_BACKEND_COMBO), {"default": UPSCALE_BACKEND_LABELS["flux_2_klein_9b"]}),
            },
        }

    RETURN_TYPES = ("BASE_PROMPT_CARD", "STRING")
    RETURN_NAMES = ("card", "filename")
    FUNCTION = "load"
    CATEGORY = "ArtsyStages/Cards"

    def load(self, backend: str = UPSCALE_BACKEND_LABELS["flux_2_klein_9b"]) -> tuple[dict[str, Any], str]:
        key = normalize_backend(backend)
        filename = UPSCALE_BACKEND_PROMPT_FILES[key]
        return (load_backend_upscale_prompt_card(key), filename)

    @classmethod
    def IS_CHANGED(cls, backend: str) -> float:
        try:
            filename = UPSCALE_BACKEND_PROMPT_FILES[normalize_backend(backend)]
            return resolve_upscale_prompt_card_path(filename).stat().st_mtime
        except (OSError, ValueError, KeyError):
            return 0.0

    @classmethod
    def VALIDATE_INPUTS(cls, backend: str) -> bool | str:
        key = normalize_backend(backend)
        if key == "illustrious":
            return "Pick a non-Illustrious upscale backend."
        if key not in UPSCALE_BACKEND_PROMPT_FILES:
            return f"No upscale prompt card mapped for backend: {backend_label(key)}"
        return True


class ResolveBackendUpscalePrompt:
    """Resolve the upscale positive prompt for the chosen backend."""

    @staticmethod
    def _prompt_for_illustrious(
        prompt_card: dict[str, Any],
        scene: dict[str, Any] | None,
        parts: dict[str, Any] | None,
    ) -> tuple[str, list[str]]:
        merged = merge_prompt_parts(parts_from_scene(scene), parts)
        return fill_base_prompt(_card_prompt(prompt_card, "Image"), merged)

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "backend": ("STRING", {"forceInput": True}),
            },
            "optional": {
                "card": ("BASE_PROMPT_CARD",),
                "scene": ("SCENE",),
                "character_card": ("CHARACTER_CARD",),
                "parts": ("PROMPT_PARTS",),
                "extra": ("STRING", {"forceInput": True}),
            },
        }

    RETURN_TYPES = ("STRING", "STRING", "STRING")
    RETURN_NAMES = ("prompt", "missing", "template_id")
    FUNCTION = "resolve"
    CATEGORY = "ArtsyStages/Stages"

    def resolve(
        self,
        backend: str,
        card: dict[str, Any] | None = None,
        scene: dict[str, Any] | None = None,
        character_card: dict[str, Any] | None = None,
        parts: dict[str, Any] | None = None,
        extra: str = "",
    ) -> tuple[str, str, str]:
        key = normalize_backend(backend)
        prompt_card = resolve_backend_upscale_prompt_card(backend, card)
        if key == "illustrious":
            prompt, missing = self._prompt_for_illustrious(prompt_card, scene, parts)
            cleaned = _cleanup_prompt(prompt)
        else:
            built = build_backend_upscale_prompt_parts(
                scene=scene,
                character_card=character_card,
                parts=parts,
                extra=extra or "",
            )
            prompt, missing = fill_base_prompt(_card_prompt(prompt_card, "Image"), built)
            cleaned = sanitize_backend_upscale_prompt(prompt)
        template_id = _as_text(prompt_card.get("id")) or _as_text(prompt_card.get("name"))
        return (cleaned, ", ".join(missing), template_id)


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_UpscaleBackendControl": UpscaleBackendControl,
    "ArtsyStages_UpscaleBackendFlags": UpscaleBackendFlags,
    "ArtsyStages_ResolveUpscaleTargetSize": ResolveUpscaleTargetSize,
    "ArtsyStages_PickUpscaleImage": PickUpscaleImage,
    "ArtsyStages_LoadBackendUpscaleBasePromptCard": LoadBackendUpscaleBasePromptCard,
    "ArtsyStages_ResolveBackendUpscalePrompt": ResolveBackendUpscalePrompt,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_UpscaleBackendControl": "Upscale Backend Control",
    "ArtsyStages_UpscaleBackendFlags": "Upscale Backend Flags",
    "ArtsyStages_ResolveUpscaleTargetSize": "Resolve Upscale Target Size",
    "ArtsyStages_PickUpscaleImage": "Pick Upscale Image",
    "ArtsyStages_LoadBackendUpscaleBasePromptCard": "Load Backend Upscale Base Prompt",
    "ArtsyStages_ResolveBackendUpscalePrompt": "Resolve Backend Upscale Prompt",
}