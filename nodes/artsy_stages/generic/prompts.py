"""Fill base prompt templates from named prompt parts."""

from __future__ import annotations

import re
from typing import Any

from ..illustrious.clothing_cards import resolve_color_markers
from .loras import (
    add_lora_text,
    empty_lora_stack,
    format_lora_stack,
    make_lora_entry,
    merge_lora_stacks,
    parse_lora_tags,
    strip_lora_tags,
)
from .scene_cards import style_prompt_card_text
from .style_cards import apply_style_selection, apply_substrate_card

PROMPT_PART_KEYS = (
    "style_prompt",
    "style_context",
    "substrate",
    "bonus",
    "character",
    "perspective",
    "eyecolor",
    "skin",
    "expression",
    "hair",
    "clothing_lora_tag",
    "clothing",
    "footwear",
    "body",
    "pose",
    "location",
    "extra",
)

# Known <part> names only. <lora:...> is left unmatched here because it contains colons.
PLACEHOLDER_RE = re.compile(r"<([a-z][a-z0-9_]*)>")
EXTRA_NEG_RE = re.compile(r"<extra_neg>")
SMOOTH_NEGATIVE_EMBEDDING = "embedding:Smooth_Negative-neg"
LAZYNEG_EMBEDDING = "embedding:lazyneg"


def _as_text(value: Any) -> str:
    """Coerce a value to a stripped string."""
    if value is None:
        return ""
    return str(value).strip()


def _join_prompt(*parts: str) -> str:
    """Join non-empty prompt fragments with comma separation."""
    cleaned = [strip_lora_tags(part).strip().strip(",") for part in parts if part and strip_lora_tags(part).strip()]
    return ", ".join(cleaned)


def _join_extra(*parts: str) -> str:
    """Join extra fragments while keeping LoRA tags for later stages."""
    cleaned = [_as_text(part).strip().strip(",") for part in parts if _as_text(part).strip()]
    return "\n".join(cleaned)


def empty_prompt_parts() -> dict[str, str]:
    """Return an empty prompt-parts mapping."""
    return {key: "" for key in PROMPT_PART_KEYS}


def parts_from_scene(scene: dict[str, Any] | None) -> dict[str, str]:
    """Take pose, perspective, expression, and extra from a resolved scene."""
    parts = empty_prompt_parts()
    if not isinstance(scene, dict):
        return parts
    prompts = scene.get("prompts") if isinstance(scene.get("prompts"), dict) else {}
    parts["pose"] = strip_lora_tags(_as_text(prompts.get("pose")))
    parts["perspective"] = strip_lora_tags(_as_text(prompts.get("perspective")))
    parts["expression"] = strip_lora_tags(_as_text(prompts.get("expression")))
    parts["extra"] = _as_text(prompts.get("extra"))
    return parts


def merge_prompt_parts(*sources: dict[str, Any] | None) -> dict[str, str]:
    """Overlay later prompt-part mappings onto earlier ones when the value is non-empty."""
    merged = empty_prompt_parts()
    for source in sources:
        if not isinstance(source, dict):
            continue
        for key in PROMPT_PART_KEYS:
            raw = _as_text(source.get(key))
            # Keep LoRA tags in extra so later stages can still load them.
            value = raw if key == "extra" else strip_lora_tags(raw)
            if value:
                merged[key] = value
    return merged


def find_placeholders(template: str) -> list[str]:
    """Return known placeholder names used in a template, in order."""
    found: list[str] = []
    for match in PLACEHOLDER_RE.finditer(template or ""):
        key = match.group(1)
        if key in PROMPT_PART_KEYS and key not in found:
            found.append(key)
    return found


def unknown_placeholders(template: str) -> list[str]:
    """Return unknown <name> tokens that are not LoRA tags."""
    found: list[str] = []
    for match in PLACEHOLDER_RE.finditer(template or ""):
        key = match.group(1)
        if key not in PROMPT_PART_KEYS and key not in found:
            found.append(key)
    return found


def _cleanup_prompt(text: str) -> str:
    """Drop empty lines and leftover commas after placeholder replacement."""
    cleaned_lines: list[str] = []
    for raw_line in (text or "").splitlines():
        pieces = [piece.strip() for piece in raw_line.split(",")]
        line = ", ".join(piece for piece in pieces if piece)
        if line:
            cleaned_lines.append(line)
    return "\n".join(cleaned_lines).strip()


def fill_eye_prompt(
    template: str,
    character_card: dict[str, Any] | None = None,
    parts: dict[str, Any] | None = None,
) -> str:
    """Fill an eye-detailer prompt, using eye color from the character card or parts."""
    merged = merge_prompt_parts(parts_from_character(character_card), parts)
    prompt, _missing = fill_base_prompt(template, merged)
    return prompt


def fill_base_prompt(template: str, parts: dict[str, str]) -> tuple[str, list[str]]:
    """Replace known <part> placeholders and return the prompt plus empty used keys."""
    missing: list[str] = []

    def replace(match: re.Match[str]) -> str:
        key = match.group(1)
        if key not in PROMPT_PART_KEYS:
            return match.group(0)
        value = strip_lora_tags(_as_text(parts.get(key)))
        if not value and key not in missing:
            missing.append(key)
        return value

    filled = strip_lora_tags(PLACEHOLDER_RE.sub(replace, template or ""))
    return _cleanup_prompt(filled), missing


def _nested_text(card: dict[str, Any], *keys: str) -> str:
    """Read a nested string field from a card dictionary."""
    current: Any = card
    for key in keys:
        if not isinstance(current, dict):
            return ""
        current = current.get(key)
    return _as_text(current)


def _scene_visibility(scene: dict[str, Any] | None) -> tuple[bool, bool]:
    """Return front/rear visibility, defaulting to front when the scene is silent."""
    if not isinstance(scene, dict):
        return True, False
    visible = scene.get("visible") if isinstance(scene.get("visible"), dict) else {}
    front = bool(visible.get("front"))
    rear = bool(visible.get("rear"))
    if not front and not rear:
        return True, False
    return front, rear


def _first_location(card: dict[str, Any]) -> str:
    """Return the selected location, or the first non-empty location on a character card."""
    locations = card.get("locations") if isinstance(card.get("locations"), dict) else {}
    selected = _as_text(locations.get("selected"))
    if selected:
        return selected
    for item in locations.get("list") or []:
        text = _as_text(item)
        if text:
            return text
    return ""


def _omit_footwear_by_perspective(parts: dict[str, str], *, perspective: str | None = None) -> None:
    """Clear the footwear part when the resolved perspective crops feet out of frame."""
    from ..shared.prompt_nl_assemble import footwear_visible_for_perspective

    text = _as_text(parts.get("perspective")) if perspective is None else _as_text(perspective)
    if not footwear_visible_for_perspective(text):
        parts["footwear"] = ""


def parts_from_character(
    card: dict[str, Any] | None,
    scene: dict[str, Any] | None = None,
    *,
    include_trigger: bool = True,
) -> dict[str, str]:
    """Build text-only prompt parts from a character card and scene visibility."""
    parts = empty_prompt_parts()
    if not isinstance(card, dict):
        return parts

    front, rear = _scene_visibility(scene)
    if include_trigger:
        prefix = _as_text(card.get("prefix"))
        trigger = _as_text(card.get("trigger"))
        if prefix and trigger and prefix.lower() == trigger.lower():
            parts["character"] = trigger
        else:
            parts["character"] = _join_prompt(prefix, trigger)
        if not parts["character"]:
            parts["character"] = _as_text(card.get("name")) or _as_text(card.get("id"))
    else:
        parts["character"] = _as_text(card.get("name")) or _as_text(card.get("id"))
    parts["eyecolor"] = _nested_text(card, "traits", "eyes")
    parts["skin"] = _nested_text(card, "traits", "skin")
    parts["hair"] = _nested_text(card, "traits", "hair")
    parts["body"] = _join_prompt(
        _nested_text(card, "body", "description"),
        _nested_text(card, "body", "front") if front else "",
        _nested_text(card, "body", "rear") if rear else "",
    )
    parts["clothing"] = resolve_color_markers(
        _join_prompt(
            _nested_text(card, "clothing", "upper_body"),
            _nested_text(card, "clothing", "lower_body"),
            _nested_text(card, "clothing", "extra_front") if front else "",
            _nested_text(card, "clothing", "extra_rear") if rear else "",
            _as_text(card.get("accessories")),
        )
    )
    parts["footwear"] = resolve_color_markers(_nested_text(card, "clothing", "footwear"))
    parts["location"] = strip_lora_tags(_first_location(card))
    parts["extra"] = resolve_color_markers(_as_text(card.get("extra")))
    scene_perspective = ""
    if isinstance(scene, dict):
        scene_prompts = scene.get("prompts") if isinstance(scene.get("prompts"), dict) else {}
        scene_perspective = _as_text(scene_prompts.get("perspective"))
    if scene_perspective:
        _omit_footwear_by_perspective(parts, perspective=scene_perspective)
    return parts


def add_clothing_lora(stack: dict[str, Any], text: str) -> str:
    """Add a clothing LoRA from a tag, mixed prompt, or bare filename."""
    raw = _as_text(text)
    if not raw:
        return ""
    if parse_lora_tags(raw):
        return add_lora_text(stack, "clothing", raw)
    leftover = strip_lora_tags(raw)
    if leftover.lower().startswith("<lora:"):
        return ""
    # Prompt-only widget text stays in the clothing part. A bare stem still loads.
    if leftover and ("," in leftover or " " in leftover):
        return leftover
    if leftover:
        stack.setdefault("entries", []).append(make_lora_entry("clothing", leftover, 1.0, 1.0, ""))
    return ""


def build_prompt_parts(
    scene: dict[str, Any] | None = None,
    character_card: dict[str, Any] | None = None,
    parts: dict[str, Any] | None = None,
    extra: str = "",
    negative: str = "",
    substrate_card: dict[str, Any] | None = None,
    style_selection: dict[str, Any] | None = None,
    style_prompt_card: dict[str, Any] | None = None,
    resolved_extra: str | None = None,
) -> tuple[dict[str, str], dict[str, Any], str]:
    """Assemble text-only prompt parts and an ordered LoRA stack."""
    built = empty_prompt_parts()
    stacks: list[dict[str, Any]] = []

    scene_parts = parts_from_scene(scene)
    built = merge_prompt_parts(built, scene_parts)
    if isinstance(scene, dict) and _as_text(scene.get("lora")):
        pose_stack = empty_lora_stack()
        add_lora_text(pose_stack, "pose", _as_text(scene.get("lora")))
        stacks.append(pose_stack)
    if scene_parts.get("extra"):
        scene_extra_stack = empty_lora_stack()
        add_lora_text(scene_extra_stack, "extra", scene_parts["extra"])
        if scene_extra_stack.get("entries"):
            stacks.append(scene_extra_stack)

    character_parts = parts_from_character(character_card, scene)
    built = merge_prompt_parts(built, character_parts)
    built["extra"] = _join_extra(scene_parts.get("extra", ""), character_parts.get("extra", ""))
    if character_parts.get("extra"):
        character_extra_stack = empty_lora_stack()
        add_lora_text(character_extra_stack, "extra", character_parts["extra"])
        if character_extra_stack.get("entries"):
            stacks.append(character_extra_stack)
    card_clothing_lora = ""
    if isinstance(character_card, dict):
        character_stack = empty_lora_stack()
        add_lora_text(
            character_stack,
            "character",
            _as_text(character_card.get("lora")),
            _as_text(character_card.get("trigger")),
        )
        stacks.append(character_stack)
        card_clothing_lora = _nested_text(character_card, "clothing", "lora")
        location_stack = empty_lora_stack()
        default_location_lora = _nested_text(character_card, "locations", "default_lora")
        if default_location_lora:
            add_lora_text(location_stack, "location", default_location_lora)
        location_text = _first_location(character_card)
        if location_text:
            add_lora_text(location_stack, "location", location_text)
        if location_stack.get("entries"):
            stacks.append(location_stack)

    overlay = empty_prompt_parts()
    overlay_stack = empty_lora_stack()
    if isinstance(parts, dict):
        for key in PROMPT_PART_KEYS:
            value = _as_text(parts.get(key))
            if not value:
                continue
            # Stage-resolved extra already carries the extra LoRA tags.
            if key == "extra" and resolved_extra is not None:
                overlay[key] = value
                continue
            source = {
                "style_context": "style",
                "substrate": "substrate",
                "bonus": "bonus",
                "character": "character",
                "clothing_lora_tag": "clothing",
                "clothing": "clothing",
                "pose": "pose",
                "location": "location",
            }.get(key, "extra")
            leftover = add_lora_text(overlay_stack, source, value)
            if leftover:
                overlay[key] = leftover
            elif key == "extra":
                overlay[key] = value
    overlay_extra = overlay.get("extra", "")
    card_extra = built.get("extra", "")
    built = merge_prompt_parts(built, overlay)
    built["extra"] = _join_extra(card_extra, overlay_extra) if overlay_extra else card_extra
    stacks.append(overlay_stack)

    extras = empty_prompt_parts()
    extra_stack = empty_lora_stack()
    card_stack = empty_lora_stack()
    extras["substrate"] = apply_substrate_card(card_stack, substrate_card)
    extras["style_context"] = _join_prompt(
        style_prompt_card_text(style_prompt_card),
        apply_style_selection(card_stack, style_selection),
    )
    stacks.append(card_stack)
    clothing_trigger = add_clothing_lora(extra_stack, card_clothing_lora)
    if clothing_trigger:
        extras["clothing_lora_tag"] = clothing_trigger
        extras["clothing"] = _join_prompt(clothing_trigger, built.get("clothing", ""))
    assembled_extra = built.get("extra", "")
    if resolved_extra is not None:
        add_lora_text(extra_stack, "extra", resolved_extra)
        assembled_extra = _as_text(resolved_extra)
    if _as_text(extra):
        add_lora_text(extra_stack, "extra", extra)
        assembled_extra = _join_extra(assembled_extra, extra)
    extras["extra"] = assembled_extra
    built = merge_prompt_parts(built, extras)
    if resolved_extra is not None or _as_text(extra):
        built["extra"] = assembled_extra
    stacks.append(extra_stack)

    card_negative = extra_negative_from_card(character_card)
    incoming_negative = strip_lora_tags(_as_text(negative))
    negative_text = incoming_negative or card_negative
    _omit_footwear_by_perspective(built)
    return built, merge_lora_stacks(*stacks), negative_text


BACKEND_UPSCALE_STRIP_PART_KEYS = frozenset(
    {"style_context", "substrate", "bonus", "clothing_lora_tag", "character"},
)


def strip_parts_for_backend_upscale(parts: dict[str, Any] | None) -> dict[str, str]:
    """Drop Illustrious-oriented slots from prebuilt prompt parts."""
    built = merge_prompt_parts(parts)
    for key in BACKEND_UPSCALE_STRIP_PART_KEYS:
        built[key] = ""
    for key in PROMPT_PART_KEYS:
        built[key] = strip_lora_tags(_as_text(built.get(key)))
    return built


def build_backend_upscale_prompt_parts(
    scene: dict[str, Any] | None = None,
    character_card: dict[str, Any] | None = None,
    parts: dict[str, Any] | None = None,
    extra: str = "",
) -> dict[str, str]:
    """Assemble text-only prompt parts for non-Illustrious upscale backends (no LoRA cards)."""
    built = merge_prompt_parts(
        parts_from_scene(scene),
        parts_from_character(character_card, scene, include_trigger=False),
    )
    overlay = strip_parts_for_backend_upscale(parts)
    built = merge_prompt_parts(built, overlay)
    extra_text = strip_lora_tags(_as_text(extra))
    if extra_text:
        built["extra"] = _join_prompt(built.get("extra", ""), extra_text)
    _omit_footwear_by_perspective(built)
    return built


def format_prompt_parts(parts: dict[str, str]) -> str:
    """Return a readable preview of non-empty prompt parts."""
    lines = [f"{key}: {parts[key]}" for key in PROMPT_PART_KEYS if _as_text(parts.get(key))]
    return "\n".join(lines)


def extra_negative_from_card(character_card: dict[str, Any] | None) -> str:
    """Return color-resolved extra negative text from a character card."""
    if not isinstance(character_card, dict):
        return ""
    return resolve_color_markers(_nested_text(character_card, "extra_negative"))


def fill_negative_prompt(
    template: str,
    extra_neg: str = "",
    use_smooth_negative: bool = False,
    use_lazyneg: bool = False,
) -> str:
    """Fill a negative template, optionally prepending embeddings."""
    extra = _as_text(extra_neg)
    raw = template or ""
    if EXTRA_NEG_RE.search(raw):
        filled = EXTRA_NEG_RE.sub(extra, raw)
    elif extra:
        filled = _join_prompt(raw, extra)
    else:
        filled = raw
    filled = _cleanup_prompt(strip_lora_tags(filled))
    prefixes: list[str] = []
    if use_smooth_negative:
        prefixes.append(SMOOTH_NEGATIVE_EMBEDDING)
    if use_lazyneg:
        prefixes.append(LAZYNEG_EMBEDDING)
    if prefixes:
        prefix = ", ".join(prefixes)
        return f"{prefix}\n{filled}" if filled else prefix
    return filled


def _card_prompt(card: dict[str, Any] | None, label: str) -> str:
    """Read a base-prompt card template or raise a clear error."""
    if not isinstance(card, dict):
        raise ValueError(f"{label} base prompt card is missing.")
    template = _as_text(card.get("prompt"))
    if not template:
        raise ValueError(f"{label} base prompt card has an empty prompt.")
    return template


class BuildPromptParts:
    """Turn scene, cards, and optional extra text into prompt parts and a LoRA stack."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "extra": ("STRING", {"default": "", "multiline": True}),
                "negative": ("STRING", {"default": "", "multiline": True}),
            },
            "optional": {
                "scene": ("SCENE",),
                "character_card": ("CHARACTER_CARD",),
                "substrate_card": ("SUBSTRATE_CARD",),
                "style_selection": ("STYLE_SELECTION",),
                "parts": ("PROMPT_PARTS",),
                "resolved_extra": ("STRING", {"forceInput": True}),
                "style_prompt_card": ("STYLE_PROMPT_CARD",),
            },
        }

    RETURN_TYPES = ("PROMPT_PARTS", "LORA_STACK", "STRING", "STRING", "STRING")
    RETURN_NAMES = ("parts", "loras", "lora_summary", "negative", "preview")
    FUNCTION = "build"
    CATEGORY = "ArtsyStages/Prompts"

    def build(
        self,
        extra: str = "",
        negative: str = "",
        scene: dict[str, Any] | None = None,
        character_card: dict[str, Any] | None = None,
        parts: dict[str, Any] | None = None,
        substrate_card: dict[str, Any] | None = None,
        style_selection: dict[str, Any] | None = None,
        resolved_extra: str | None = None,
        style_prompt_card: dict[str, Any] | None = None,
    ) -> tuple[dict[str, str], dict[str, Any], str, str, str]:
        built, loras, negative_text = build_prompt_parts(
            scene=scene,
            character_card=character_card,
            parts=parts,
            extra=extra,
            negative=negative,
            substrate_card=substrate_card,
            style_selection=style_selection,
            style_prompt_card=style_prompt_card,
            resolved_extra=resolved_extra,
        )
        return (built, loras, format_lora_stack(loras), negative_text, format_prompt_parts(built))


class AssembleSimplePromptParts:
    """Build PROMPT_PARTS for card-driven workflows without scene compose."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {},
            "optional": {
                "style_prompt_card": ("STYLE_PROMPT_CARD",),
                "extra": ("STRING", {"default": "", "multiline": True}),
            },
        }

    RETURN_TYPES = ("PROMPT_PARTS", "STRING")
    RETURN_NAMES = ("parts", "preview")
    FUNCTION = "assemble"
    CATEGORY = "ArtsyStages/Prompts"

    def assemble(
        self,
        style_prompt_card: dict[str, Any] | None = None,
        extra: str = "",
    ) -> tuple[dict[str, str], str]:
        parts = empty_prompt_parts()
        parts["style_prompt"] = style_prompt_card_text(style_prompt_card)
        parts["extra"] = _as_text(extra)
        return parts, format_prompt_parts(parts)


class FillBasePrompt:
    """Replace base-prompt placeholders with prompt parts."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "card": ("BASE_PROMPT_CARD",),
            },
            "optional": {
                "scene": ("SCENE",),
                "parts": ("PROMPT_PARTS",),
            },
        }

    RETURN_TYPES = ("STRING", "STRING", "STRING", "PROMPT_PARTS")
    RETURN_NAMES = ("prompt", "template", "missing", "parts")
    FUNCTION = "fill"
    CATEGORY = "ArtsyStages/Prompts"

    def fill(
        self,
        card: dict[str, Any],
        scene: dict[str, Any] | None = None,
        parts: dict[str, Any] | None = None,
    ) -> tuple[str, str, str, dict[str, str]]:
        template = _card_prompt(card, "Image")
        merged = merge_prompt_parts(parts_from_scene(scene), parts)
        prompt, missing = fill_base_prompt(template, merged)
        return (prompt, template, ", ".join(missing), merged)


class FillStagePrompts:
    """Fill the image and face base prompts from the same prompt parts."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "image_card": ("BASE_PROMPT_CARD",),
            },
            "optional": {
                "face_card": ("BASE_PROMPT_CARD",),
                "parts": ("PROMPT_PARTS",),
                "scene": ("SCENE",),
            },
        }

    RETURN_TYPES = ("STRING", "STRING", "STRING", "STRING", "PROMPT_PARTS")
    RETURN_NAMES = ("image_prompt", "face_prompt", "image_missing", "face_missing", "parts")
    FUNCTION = "fill"
    CATEGORY = "ArtsyStages/Prompts"

    def fill(
        self,
        image_card: dict[str, Any],
        face_card: dict[str, Any] | None = None,
        parts: dict[str, Any] | None = None,
        scene: dict[str, Any] | None = None,
    ) -> tuple[str, str, str, str, dict[str, str]]:
        merged = merge_prompt_parts(parts_from_scene(scene), parts)
        image_prompt, image_missing = fill_base_prompt(_card_prompt(image_card, "Image"), merged)
        face_prompt = ""
        face_missing: list[str] = []
        if isinstance(face_card, dict) and _as_text(face_card.get("prompt")):
            face_prompt, face_missing = fill_base_prompt(_card_prompt(face_card, "Face"), merged)
        return (
            image_prompt,
            face_prompt,
            ", ".join(image_missing),
            ", ".join(face_missing),
            merged,
        )


class Extra:
    """Hold the base extra prompt, including optional LoRA tags and free prompt text."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "extra": ("STRING", {"default": "", "multiline": True}),
            },
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("extra",)
    FUNCTION = "build"
    CATEGORY = "ArtsyStages/Prompts"

    def build(self, extra: str = "") -> tuple[str]:
        return (extra if isinstance(extra, str) else str(extra or ""),)


class FillNegativePrompt:
    """Fill a negative base-prompt card with card extra negatives and optional embeddings."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "card": ("BASE_PROMPT_CARD",),
                "use_smooth_negative": ("BOOLEAN", {"default": False}),
                "use_lazyneg": ("BOOLEAN", {"default": False}),
                "custom_negative": ("STRING", {"default": "", "multiline": True}),
            },
            "optional": {
                "character_card": ("CHARACTER_CARD",),
            },
        }

    RETURN_TYPES = ("STRING", "STRING")
    RETURN_NAMES = ("negative", "template")
    FUNCTION = "fill"
    CATEGORY = "ArtsyStages/Prompts"

    def fill(
        self,
        card: dict[str, Any],
        use_smooth_negative: bool = False,
        use_lazyneg: bool = False,
        custom_negative: str = "",
        character_card: dict[str, Any] | None = None,
    ) -> tuple[str, str]:
        template = _card_prompt(card, "Negative")
        negative = fill_negative_prompt(
            template,
            extra_negative_from_card(character_card),
            use_smooth_negative=bool(use_smooth_negative),
            use_lazyneg=bool(use_lazyneg),
        )
        negative = _join_prompt(negative, _as_text(custom_negative))
        return (negative, template)


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_BuildPromptParts": BuildPromptParts,
    "ArtsyStages_AssembleSimplePromptParts": AssembleSimplePromptParts,
    "ArtsyStages_FillBasePrompt": FillBasePrompt,
    "ArtsyStages_FillStagePrompts": FillStagePrompts,
    "ArtsyStages_FillNegativePrompt": FillNegativePrompt,
    "ArtsyStages_Extra": Extra,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_BuildPromptParts": "Build Illustrious Prompt Parts",
    "ArtsyStages_AssembleSimplePromptParts": "Assemble Simple Prompt Parts",
    "ArtsyStages_FillBasePrompt": "Fill Base Prompt",
    "ArtsyStages_FillStagePrompts": "Fill Stage Prompts",
    "ArtsyStages_FillNegativePrompt": "Fill Negative Prompt",
    "ArtsyStages_Extra": "Extra",
}
