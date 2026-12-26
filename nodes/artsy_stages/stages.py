"""Seed, per-stage settings, and stage override resolving."""

from __future__ import annotations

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
DEFAULT_EYE_PROMPT = (
    "<eyecolor>, (detailed eyes:1.2), (detailed irises:1.1), perfect smooth skin, "
    "eye highlights, clear iris, round iris, round pupil, black pupils"
)
REFINE_PRESETS: dict[str, tuple[int, float]] = {
    "light": (4, 0.10),
    "medium": (8, 0.20),
    "strong": (12, 0.30),
    "very_strong": (20, 0.50),
}

# Image keeps denoise at 1.0 and scales steps. Refine stages use the polish table.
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
    from .loras import empty_lora_stack, make_lora_entry

    stack = empty_lora_stack()
    for name, weight in ((lora_1, weight_1), (lora_2, weight_2)):
        clean = _as_text(name)
        if clean:
            stack["entries"].append(make_lora_entry("extra", clean, _as_float(weight, 1.0)))
    return stack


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


class EyeDetailSettings:
    """Compact eye-detailer settings: checkpoint, optional LoRAs, and an eye-color prompt."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        checkpoints = checkpoint_choices()
        loras = lora_choices()
        return {
            "required": {
                "enabled": ("BOOLEAN", {"default": True}),
                "strength": (list(STRENGTH_CHOICES), {"default": "medium"}),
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

    RETURN_TYPES = ("BOOLEAN", "INT", "FLOAT", "*", "LORA_STACK", "STRING", "STRING")
    RETURN_NAMES = ("enabled", "steps", "denoise", "checkpoint", "loras", "prompt", "strength")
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
    ) -> tuple[bool, int, float, str, dict[str, Any], str, str]:
        from .prompts import fill_eye_prompt

        chosen_strength = _as_text(strength) or "medium"
        if chosen_strength not in STRENGTH_CHOICES:
            chosen_strength = "medium"
        steps, denoise = strength_values("eye", chosen_strength)
        filled = fill_eye_prompt(prompt or DEFAULT_EYE_PROMPT, character_card=character_card, parts=parts)
        return (
            _as_bool(enabled, True),
            steps,
            denoise,
            _as_text(checkpoint),
            build_eye_lora_stack(lora_1, weight_1, lora_2, weight_2),
            filled,
            chosen_strength,
        )


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_Seed": Seed,
    "ArtsyStages_SelectCheckpoint": SelectCheckpoint,
    "ArtsyStages_StageSettings": StageSettings,
    "ArtsyStages_StageControl": StageControl,
    "ArtsyStages_ApplyStageStrength": ApplyStageStrength,
    "ArtsyStages_ResolveStage": ResolveStage,
    "ArtsyStages_StageToggle": StageToggle,
    "ArtsyStages_EyeDetailSettings": EyeDetailSettings,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_Seed": "Seed",
    "ArtsyStages_SelectCheckpoint": "Select Checkpoint",
    "ArtsyStages_StageSettings": "Stage Settings",
    "ArtsyStages_StageControl": "Stage Control",
    "ArtsyStages_ApplyStageStrength": "Apply Stage Strength",
    "ArtsyStages_ResolveStage": "Resolve Stage",
    "ArtsyStages_StageToggle": "Stage Toggle",
    "ArtsyStages_EyeDetailSettings": "Eye Detail Settings",
}
