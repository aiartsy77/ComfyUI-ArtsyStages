"""ComfyUI nodes for save labels, paths, and gallery writes."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ...shared.config import (
    CONFIG_PATH,
    SAVE_PROFILE_KREA2,
    generic_save_profile_choices,
    normalize_save_profile,
    save_mode_choices,
)
from ..upscale_backends import backend_label
from .constants import MANUAL_EXTRA_SUBFOLDER_CHOICES, MANUAL_IMAGE_SAVE_PROFILES
from .illustrious_labels import build_save_labels
from .modes import all_generic_mode_choices, generic_mode_choices, pick_illustrious_save_mode
from .paths import (
    resolve_generic_save_path,
    resolve_manual_image_save_path,
    resolve_save_path,
    unique_path,
)
from .png import scene_metadata, write_png
from .properties import (
    add_save_property,
    empty_save_labels,
    labels_hash,
    labels_properties,
)
from .templates import derive_generic_save_tokens
from .util import as_bool, as_text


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
            eye_enabled=None if eye_enabled is None else as_bool(eye_enabled, False),
            eye_strength=eye_strength,
            eye_checkpoint=eye_checkpoint,
            final_enabled=None if final_enabled is None else as_bool(final_enabled, True),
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
        return (pick_illustrious_save_mode(mode),)

    @classmethod
    def IS_CHANGED(cls, mode: str = "") -> str:
        try:
            mtime = CONFIG_PATH.stat().st_mtime
        except OSError:
            mtime = 0.0
        return f"{mtime}|{as_text(mode)}"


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
        target = Path(as_text(full_path))
        if not target.name:
            raise ValueError("Save path is empty.")
        metadata: dict[str, Any] = {}
        if isinstance(labels, dict):
            metadata.update(labels_properties(labels))
            tokens = labels.get("tokens") if isinstance(labels.get("tokens"), dict) else {}
            if tokens:
                metadata["upscale_backend"] = as_text(labels.get("upscale_backend") or "illustrious")
                metadata["upscale_backend_label"] = as_text(
                    labels.get("upscale_backend_label") or backend_label(metadata["upscale_backend"])
                )
                runs = labels.get("runs")
                if isinstance(runs, dict):
                    metadata["artsy_runs"] = runs
                    for run_key, run_payload in runs.items():
                        if not isinstance(run_payload, dict):
                            continue
                        prefix = f"artsy_{run_key}"
                        metadata[f"{prefix}_checkpoint"] = as_text(run_payload.get("checkpoint"))
                        substrate = run_payload.get("substrate") if isinstance(run_payload.get("substrate"), dict) else {}
                        metadata[f"{prefix}_substrate"] = as_text(substrate.get("id"))
                        metadata[f"{prefix}_style_prompt"] = as_text(run_payload.get("style_prompt"))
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
        if not as_text(key):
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
        if not include_datetime and not include_seed and not as_text(custom_name):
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