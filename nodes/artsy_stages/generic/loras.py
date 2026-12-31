"""Parse LoRA tags, build an ordered stack, and apply it to MODEL/CLIP."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

# Filename-only tags such as <lora:Yuna Moon:0.7> or <lora:name:0.8:0.6>.
LORA_TAG_RE = re.compile(
    r"<lora:([^:>]+)(?::([-+]?\d*\.?\d+))?(?::([-+]?\d*\.?\d+))?>",
    re.IGNORECASE,
)

LORA_SOURCE_ORDER = (
    "substrate",
    "bonus",
    "style",
    "character",
    "clothing",
    "pose",
    "location",
    "extra",
)

FACE_SOURCES = {"substrate", "bonus", "style", "character", "extra"}
STAGE_CHOICES = ("image", "polish", "upscale", "face", "eye")

STYLE_TRIGGER_PLACEMENTS = (
    "prepend prompt",
    "prepend style prompt",
    "append style prompt",
    "append prompt",
)
_STYLE_SOURCES = frozenset({"style"})


def _as_text(value: Any) -> str:
    """Coerce a value to a stripped string."""
    if value is None:
        return ""
    return str(value).strip()


def _as_weight(value: str | None, default: float = 1.0) -> float:
    """Parse a LoRA weight, falling back when the token is missing or invalid."""
    if value is None or str(value).strip() == "":
        return default
    try:
        return float(value)
    except ValueError:
        return default


def empty_lora_stack() -> dict[str, Any]:
    """Return an empty LoRA stack."""
    return {"entries": []}


def format_lora_tag(name: str, model_weight: float, clip_weight: float) -> str:
    """Rebuild a compact LoRA tag from parsed fields."""
    if abs(model_weight - clip_weight) < 1e-9:
        return f"<lora:{name}:{_format_weight(model_weight)}>"
    return f"<lora:{name}:{_format_weight(model_weight)}:{_format_weight(clip_weight)}>"


def _format_weight(weight: float) -> str:
    """Format a weight without trailing zeros when it is a whole number."""
    text = f"{weight:.4f}".rstrip("0").rstrip(".")
    return text or "0"


def parse_lora_tags(text: str) -> list[dict[str, Any]]:
    """Return parsed LoRA tags found in a string, in order."""
    entries: list[dict[str, Any]] = []
    for match in LORA_TAG_RE.finditer(text or ""):
        name = match.group(1).strip()
        if not name:
            continue
        model_weight = _as_weight(match.group(2), 1.0)
        clip_weight = _as_weight(match.group(3), model_weight)
        entries.append(
            {
                "name": name,
                "model_weight": model_weight,
                "clip_weight": clip_weight,
                "tag": format_lora_tag(name, model_weight, clip_weight),
            }
        )
    return entries


def strip_lora_tags(text: str) -> str:
    """Remove LoRA tags and collapse leftover spaces."""
    stripped = LORA_TAG_RE.sub(" ", text or "")
    stripped = re.sub(r"[ \t]{2,}", " ", stripped)
    return stripped.strip(" ,")


def split_lora_text(text: str) -> tuple[list[dict[str, Any]], str]:
    """Split a mixed LoRA+prompt string into tags and remaining trigger text."""
    return parse_lora_tags(text), strip_lora_tags(text)


def make_lora_entry(
    source: str,
    name: str,
    model_weight: float = 1.0,
    clip_weight: float | None = None,
    trigger: str = "",
) -> dict[str, Any]:
    """Build one stack entry."""
    clip = model_weight if clip_weight is None else clip_weight
    clean_name = _as_text(name)
    return {
        "source": _as_text(source) or "extra",
        "name": clean_name,
        "model_weight": float(model_weight),
        "clip_weight": float(clip),
        "tag": format_lora_tag(clean_name, float(model_weight), float(clip)),
        "trigger": _as_text(trigger),
    }


def add_lora_tags_only(stack: dict[str, Any], source: str, text: str) -> None:
    """Append LoRA tags from text without storing leftover prompt words as triggers."""
    for tag in parse_lora_tags(text):
        stack.setdefault("entries", []).append(
            make_lora_entry(
                source,
                tag["name"],
                tag["model_weight"],
                tag["clip_weight"],
                "",
            )
        )


def add_lora_text(
    stack: dict[str, Any],
    source: str,
    text: str,
    trigger: str = "",
) -> str:
    """Append every LoRA tag from text and return the leftover prompt words."""
    tags, remainder = split_lora_text(text)
    extra_trigger = _as_text(trigger)
    leftover = ", ".join(part for part in (remainder, extra_trigger) if part)
    entries = stack.setdefault("entries", [])
    for index, tag in enumerate(tags):
        entries.append(
            make_lora_entry(
                source,
                tag["name"],
                tag["model_weight"],
                tag["clip_weight"],
                leftover if index == 0 else "",
            )
        )
    return leftover if tags else ", ".join(part for part in (strip_lora_tags(text), extra_trigger) if part)


def _copy_lora_stack_metadata(dest: dict[str, Any], stack: dict[str, Any]) -> None:
    placement = _as_text(stack.get("style_trigger_placement"))
    if placement:
        dest["style_trigger_placement"] = placement
        dest["style_triggers_in_prompt"] = True


def merge_lora_stacks(*stacks: dict[str, Any] | None) -> dict[str, Any]:
    """Concatenate stack entries, keeping source order stable."""
    merged = empty_lora_stack()
    collected: list[dict[str, Any]] = []
    for stack in stacks:
        if not isinstance(stack, dict):
            continue
        _copy_lora_stack_metadata(merged, stack)
        for entry in stack.get("entries") or []:
            if isinstance(entry, dict) and _as_text(entry.get("name")):
                collected.append(dict(entry))
    order = {name: index for index, name in enumerate(LORA_SOURCE_ORDER)}
    collected.sort(key=lambda item: order.get(_as_text(item.get("source")), len(order)))
    merged["entries"] = collected
    return merged


def normalize_lora_stack(stack: dict[str, Any] | None) -> dict[str, Any]:
    """Return a stack dict even when a node receives an empty optional input."""
    if not isinstance(stack, dict):
        return empty_lora_stack()
    entries = []
    for entry in stack.get("entries") or []:
        if not isinstance(entry, dict):
            continue
        name = _as_text(entry.get("name"))
        if not name:
            continue
        entries.append(
            make_lora_entry(
                _as_text(entry.get("source")) or "extra",
                name,
                float(entry.get("model_weight") or 1.0),
                float(entry.get("clip_weight") if entry.get("clip_weight") is not None else entry.get("model_weight") or 1.0),
                _as_text(entry.get("trigger")),
            )
        )
    return {"entries": entries}


def filter_lora_stack(
    stack: dict[str, Any] | None,
    stage: str = "image",
) -> dict[str, Any]:
    """Keep the LoRAs that belong on the requested sampler stage."""
    normalized = normalize_lora_stack(stack)
    chosen = _as_text(stage) or "image"
    if chosen != "face":
        return normalized
    return {
        "entries": [
            entry
            for entry in normalized["entries"]
            if _as_text(entry.get("source")) in FACE_SOURCES
        ]
    }


def format_lora_stack(stack: dict[str, Any] | None) -> str:
    """Return a readable one-line summary of a stack."""
    entries = normalize_lora_stack(stack)["entries"]
    if not entries:
        return ""
    parts = []
    for entry in entries:
        source = _as_text(entry.get("source")) or "extra"
        name = _as_text(entry.get("name"))
        weight = _format_weight(float(entry.get("model_weight") or 1.0))
        parts.append(f"{source}:{name}@{weight}")
    return "; ".join(parts)


def build_lora_file_index() -> list[tuple[str, str]]:
    """Return installed LoRA paths as (original, posix) pairs for fast repeated lookups."""
    import folder_paths

    available = folder_paths.get_filename_list("loras")
    return [(item, item.replace("\\", "/")) for item in available]


def build_lora_lookup(lora_index: list[tuple[str, str]] | None = None) -> dict[str, str]:
    """Map lowercase path, filename, and stem keys to a ComfyUI LoRA list entry."""
    if lora_index is None:
        lora_index = build_lora_file_index()
    lookup: dict[str, str] = {}
    for original, posix in lora_index:
        lookup[posix.lower()] = original
        lookup[Path(posix).name.lower()] = original
        lookup.setdefault(Path(posix).stem.lower(), original)
    return lookup


def resolve_lora_file(
    name: str,
    lora_index: list[tuple[str, str]] | None = None,
    lora_lookup: dict[str, str] | None = None,
) -> str | None:
    """Find a LoRA file by relative path, filename, or stem."""
    raw = _as_text(name).replace("\\", "/")
    if not raw:
        return None
    candidates = [raw]
    if not Path(raw).suffix:
        candidates.extend([f"{raw}.safetensors", f"{raw}.ckpt", f"{raw}.pt"])
    if lora_lookup is not None:
        for candidate in candidates:
            matched = lora_lookup.get(candidate.lower())
            if not matched:
                matched = lora_lookup.get(Path(candidate).name.lower())
            if matched:
                return matched
        stem = Path(raw).stem.lower()
        matched = lora_lookup.get(stem)
        if matched:
            return matched
    if lora_index is None:
        lora_index = build_lora_file_index()
    for candidate in candidates:
        candidate_name = Path(candidate).name.lower()
        for original, posix in lora_index:
            if posix.lower() == candidate.lower() or Path(posix).name.lower() == candidate_name:
                return original
    stem = Path(raw).stem.lower()
    for original, posix in lora_index:
        if Path(posix).stem.lower() == stem:
            return original
    for original, posix in lora_index:
        filename = Path(posix).name.lower()
        if filename.startswith(stem) or posix.lower().startswith(raw.lower()):
            return original
    return None


def extra_prompt_text(extra: str) -> str:
    """Return extra prompt words with LoRA tags removed."""
    return strip_lora_tags(extra).strip()


def append_prompt_line(prompt: str, extra: str) -> str:
    """Append extra text to a prompt on a new line when extra is present."""
    base = _as_text(prompt)
    add = _as_text(extra)
    if not add:
        return prompt or ""
    if not base:
        return add
    return f"{base}\n{add}"


def prepend_prompt_line(prompt: str, extra: str) -> str:
    """Prepend extra text on a new line above the base prompt when extra is present."""
    base = _as_text(prompt)
    add = _as_text(extra)
    if not add:
        return prompt or ""
    if not base:
        return add
    return f"{add}\n{base}"


def enrich_lora_stack_triggers(stack: dict[str, Any] | None) -> dict[str, Any]:
    """Fill missing entry triggers from LoRA sidecars and safetensors metadata."""
    from ..shared.lora_library import resolve_lora_info

    normalized = normalize_lora_stack(stack)
    for entry in normalized["entries"]:
        if _as_text(entry.get("trigger")):
            continue
        name = _as_text(entry.get("name"))
        resolved = resolve_lora_file(name)
        if not resolved:
            continue
        try:
            trigger = _as_text(resolve_lora_info(resolved).get("trigger"))
        except (OSError, ValueError, FileNotFoundError):
            trigger = ""
        if trigger:
            entry["trigger"] = trigger
    return normalized


def lora_stack_trigger_text(
    stack: dict[str, Any] | None,
    extra: str = "",
    *,
    sources: frozenset[str] | None = None,
    exclude_sources: frozenset[str] | None = None,
) -> str:
    """Collect trigger words from stack entries and leftover extra text (no LoRA tags)."""
    enriched = enrich_lora_stack_triggers(stack)
    parts: list[str] = []
    seen: set[str] = set()
    for entry in enriched["entries"]:
        source = _as_text(entry.get("source")) or "extra"
        if sources is not None and source not in sources:
            continue
        if exclude_sources is not None and source in exclude_sources:
            continue
        trigger = _as_text(entry.get("trigger"))
        if not trigger:
            continue
        key = trigger.lower()
        if key in seen:
            continue
        seen.add(key)
        parts.append(trigger)
    extra_words = extra_prompt_text(extra)
    if extra_words:
        key = extra_words.lower()
        if key not in seen:
            parts.append(extra_words)
    return ", ".join(parts)


def lora_stack_style_trigger_text(stack: dict[str, Any] | None) -> str:
    """Collect trigger words from style-source stack entries only."""
    return lora_stack_trigger_text(stack, sources=_STYLE_SOURCES)


def style_trigger_placement_on_stack(stack: dict[str, Any] | None) -> str:
    if not isinstance(stack, dict):
        return ""
    return _as_text(stack.get("style_trigger_placement"))


def build_manual_lora_stack(
    *slot_pairs: tuple[str, float],
    extra_text: str = "",
) -> dict[str, Any]:
    """Build a LoRA stack from optional filename slots and extra `<lora:…>` text."""
    stack = empty_lora_stack()
    for name, weight in slot_pairs:
        clean = _as_text(name)
        if clean:
            stack["entries"].append(make_lora_entry("extra", clean, float(weight)))
    if _as_text(extra_text):
        add_lora_text(stack, "extra", extra_text)
    return stack


def apply_lora_stack(model: Any, clip: Any, stack: dict[str, Any] | None) -> tuple[Any, Any, list[str], list[str]]:
    """Apply each stack entry to MODEL/CLIP. Missing files are skipped."""
    import comfy.sd
    import comfy.utils
    import folder_paths

    applied: list[str] = []
    missing: list[str] = []
    model_lora = model
    clip_lora = clip

    for entry in normalize_lora_stack(stack)["entries"]:
        name = _as_text(entry.get("name"))
        resolved = resolve_lora_file(name)
        if not resolved:
            missing.append(name)
            print(f"[ArtsyStages] LoRA not found, skipped: {name}")
            continue
        lora_path = folder_paths.get_full_path("loras", resolved)
        if not lora_path:
            missing.append(name)
            print(f"[ArtsyStages] LoRA path missing, skipped: {name}")
            continue
        model_weight = float(entry.get("model_weight") or 1.0)
        clip_weight = float(entry.get("clip_weight") if entry.get("clip_weight") is not None else model_weight)
        print(f"[ArtsyStages] Applying LoRA {resolved} ({model_weight}/{clip_weight}) from {entry.get('source')}")
        lora = comfy.utils.load_torch_file(lora_path, safe_load=True)
        model_lora, clip_lora = comfy.sd.load_lora_for_models(
            model_lora,
            clip_lora,
            lora,
            model_weight,
            clip_weight,
        )
        applied.append(f"{entry.get('source')}:{resolved}@{_format_weight(model_weight)}")

    return model_lora, clip_lora, applied, missing


class ManualImageLoras:
    """Optional LoRA slots for manual image workflows (e.g. MiniMax H3 Image), with triggers appended to the prompt."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        from .stages import lora_choices

        loras = lora_choices()
        return {
            "required": {
                "lora_1": (loras, {"default": loras[0]}),
                "weight_1": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 2.0, "step": 0.05}),
                "lora_2": (loras, {"default": loras[0]}),
                "weight_2": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 2.0, "step": 0.05}),
                "lora_3": (loras, {"default": loras[0]}),
                "weight_3": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 2.0, "step": 0.05}),
                "lora_4": (loras, {"default": loras[0]}),
                "weight_4": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 2.0, "step": 0.05}),
                "lora_5": (loras, {"default": loras[0]}),
                "weight_5": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 2.0, "step": 0.05}),
                "lora_6": (loras, {"default": loras[0]}),
                "weight_6": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 2.0, "step": 0.05}),
                "extra": ("STRING", {"default": "", "multiline": True}),
            },
            "optional": {
                "prompt": ("STRING", {"forceInput": True}),
            },
        }

    RETURN_TYPES = ("LORA_STACK", "STRING", "STRING", "STRING")
    RETURN_NAMES = ("loras", "triggers", "prompt", "summary")
    FUNCTION = "build"
    CATEGORY = "ArtsyStages/LoRAs"

    def build(
        self,
        lora_1: str = "",
        weight_1: float = 1.0,
        lora_2: str = "",
        weight_2: float = 1.0,
        lora_3: str = "",
        weight_3: float = 1.0,
        lora_4: str = "",
        weight_4: float = 1.0,
        lora_5: str = "",
        weight_5: float = 1.0,
        lora_6: str = "",
        weight_6: float = 1.0,
        extra: str = "",
        prompt: str = "",
    ) -> tuple[dict[str, Any], str, str, str]:
        stack = build_manual_lora_stack(
            (lora_1, weight_1),
            (lora_2, weight_2),
            (lora_3, weight_3),
            (lora_4, weight_4),
            (lora_5, weight_5),
            (lora_6, weight_6),
            extra_text=extra,
        )
        stack = enrich_lora_stack_triggers(stack)
        triggers = lora_stack_trigger_text(stack, extra)
        return (
            stack,
            triggers,
            append_prompt_line(prompt, triggers),
            format_lora_stack(stack),
        )


class UpscaleBackendLoras:
    """Optional LoRA slots for non-Illustrious upscale backends, plus extra trigger text."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        from .stages import lora_choices

        loras = lora_choices()
        return {
            "required": {
                "lora_1": (loras, {"default": loras[0]}),
                "weight_1": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 2.0, "step": 0.05}),
                "lora_2": (loras, {"default": loras[0]}),
                "weight_2": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 2.0, "step": 0.05}),
                "lora_3": (loras, {"default": loras[0]}),
                "weight_3": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 2.0, "step": 0.05}),
                "lora_4": (loras, {"default": loras[0]}),
                "weight_4": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 2.0, "step": 0.05}),
                "extra": ("STRING", {"default": "", "multiline": True}),
            },
            "optional": {
                "prompt": ("STRING", {"forceInput": True}),
            },
        }

    RETURN_TYPES = ("LORA_STACK", "STRING", "STRING", "STRING")
    RETURN_NAMES = ("loras", "extra", "prompt", "summary")
    FUNCTION = "build"
    CATEGORY = "ArtsyStages/LoRAs"

    def build(
        self,
        lora_1: str = "",
        weight_1: float = 1.0,
        lora_2: str = "",
        weight_2: float = 1.0,
        lora_3: str = "",
        weight_3: float = 1.0,
        lora_4: str = "",
        weight_4: float = 1.0,
        extra: str = "",
        prompt: str = "",
    ) -> tuple[dict[str, Any], str, str, str]:
        stack = build_manual_lora_stack(
            (lora_1, weight_1),
            (lora_2, weight_2),
            (lora_3, weight_3),
            (lora_4, weight_4),
            extra_text=extra,
        )
        extra_text = extra_prompt_text(extra)
        return stack, extra_text, append_prompt_line(prompt, extra_text), format_lora_stack(stack)


class ScaleLoraStackWeights:
    """Override character and clothing LoRA weights on an existing stack (stage settings)."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "loras": ("LORA_STACK",),
            },
            "optional": {
                "character_weight": ("FLOAT", {"default": -1.0, "min": -1.0, "max": 2.0, "step": 0.05}),
                "clothing_weight": ("FLOAT", {"default": -1.0, "min": -1.0, "max": 2.0, "step": 0.05}),
            },
        }

    RETURN_TYPES = ("LORA_STACK",)
    RETURN_NAMES = ("loras",)
    FUNCTION = "scale"
    CATEGORY = "ArtsyStages/LoRAs"

    def scale(
        self,
        loras: dict[str, Any],
        character_weight: float = -1.0,
        clothing_weight: float = -1.0,
    ) -> tuple[dict[str, Any]]:
        from .stages import scale_lora_weights

        return (scale_lora_weights(loras, character_weight, clothing_weight),)


class AppendLoraTriggers:
    """Append LoRA stack trigger words to a prompt when they are not already present."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "prompt": ("STRING", {"forceInput": True, "default": ""}),
                "loras": ("LORA_STACK",),
            },
        }

    RETURN_TYPES = ("STRING", "STRING")
    RETURN_NAMES = ("prompt", "triggers")
    FUNCTION = "append"
    CATEGORY = "ArtsyStages/LoRAs"

    def append(self, prompt: str, loras: dict[str, Any]) -> tuple[str, str]:
        stack = enrich_lora_stack_triggers(loras)
        exclude = _STYLE_SOURCES if loras.get("style_triggers_in_prompt") else None
        triggers = lora_stack_trigger_text(stack, exclude_sources=exclude)
        existing = _as_text(prompt).lower()
        missing = [
            part.strip()
            for part in triggers.split(",")
            if part.strip() and part.strip().lower() not in existing
        ]
        return (append_prompt_line(prompt, ", ".join(missing)), triggers)


class ApplyLoraStack:
    """Apply an ArtsyStages LoRA stack to MODEL and CLIP."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "model": ("MODEL",),
                "clip": ("CLIP",),
                "loras": ("LORA_STACK",),
                "stage": (list(STAGE_CHOICES), {"default": "image"}),
                "enabled": ("BOOLEAN", {"default": True}),
            },
        }

    RETURN_TYPES = ("MODEL", "CLIP", "STRING", "STRING")
    RETURN_NAMES = ("model", "clip", "applied", "missing")
    FUNCTION = "apply"
    CATEGORY = "ArtsyStages/LoRAs"

    def apply(
        self,
        model: Any,
        clip: Any,
        loras: dict[str, Any],
        stage: str = "image",
        enabled: bool = True,
        character_weight: float = -1.0,
        clothing_weight: float = -1.0,
    ) -> tuple[Any, Any, str, str]:
        if not enabled:
            return (model, clip, "", "")
        from .stages import scale_lora_weights

        loras = scale_lora_weights(loras, character_weight, clothing_weight)
        filtered = filter_lora_stack(loras, stage=stage)
        model_lora, clip_lora, applied, missing = apply_lora_stack(model, clip, filtered)
        return (model_lora, clip_lora, "; ".join(applied), ", ".join(missing))


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_ManualImageLoras": ManualImageLoras,
    "ArtsyStages_UpscaleBackendLoras": UpscaleBackendLoras,
    "ArtsyStages_ScaleLoraStackWeights": ScaleLoraStackWeights,
    "ArtsyStages_AppendLoraTriggers": AppendLoraTriggers,
    "ArtsyStages_ApplyLoraStack": ApplyLoraStack,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_ManualImageLoras": "Manual Image LoRAs",
    "ArtsyStages_UpscaleBackendLoras": "Upscale Backend LoRAs",
    "ArtsyStages_ScaleLoraStackWeights": "Scale LoRA Stack Weights",
    "ArtsyStages_AppendLoraTriggers": "Append LoRA Triggers",
    "ArtsyStages_ApplyLoraStack": "Apply LoRA Stack",
}
