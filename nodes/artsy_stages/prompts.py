"""Fill base prompt templates from named prompt parts."""

from __future__ import annotations

import re
from typing import Any

PROMPT_PART_KEYS = (
    "style_context",
    "substrate",
    "bonus",
    "character",
    "perspective",
    "eyecolor",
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

# Known <part> names only. <lora:...> is left untouched because it contains colons.
PLACEHOLDER_RE = re.compile(r"<([a-z][a-z0-9_]*)>")


def _as_text(value: Any) -> str:
    """Coerce a value to a stripped string."""
    if value is None:
        return ""
    return str(value).strip()


def empty_prompt_parts() -> dict[str, str]:
    """Return an empty prompt-parts mapping."""
    return {key: "" for key in PROMPT_PART_KEYS}


def parts_from_scene(scene: dict[str, Any] | None) -> dict[str, str]:
    """Take pose, perspective, expression, and extra from a resolved scene."""
    parts = empty_prompt_parts()
    if not isinstance(scene, dict):
        return parts
    prompts = scene.get("prompts") if isinstance(scene.get("prompts"), dict) else {}
    parts["pose"] = _as_text(prompts.get("pose"))
    parts["perspective"] = _as_text(prompts.get("perspective"))
    parts["expression"] = _as_text(prompts.get("expression"))
    parts["extra"] = _as_text(prompts.get("extra"))
    return parts


def merge_prompt_parts(*sources: dict[str, Any] | None) -> dict[str, str]:
    """Overlay later prompt-part mappings onto earlier ones when the value is non-empty."""
    merged = empty_prompt_parts()
    for source in sources:
        if not isinstance(source, dict):
            continue
        for key in PROMPT_PART_KEYS:
            value = _as_text(source.get(key))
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


def fill_base_prompt(template: str, parts: dict[str, str]) -> tuple[str, list[str]]:
    """Replace known <part> placeholders and return the prompt plus empty used keys."""
    missing: list[str] = []

    def replace(match: re.Match[str]) -> str:
        key = match.group(1)
        if key not in PROMPT_PART_KEYS:
            return match.group(0)
        value = _as_text(parts.get(key))
        if not value and key not in missing:
            missing.append(key)
        return value

    filled = PLACEHOLDER_RE.sub(replace, template or "")
    return _cleanup_prompt(filled), missing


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
        if not isinstance(card, dict):
            raise ValueError("Base prompt card is missing.")
        template = _as_text(card.get("prompt"))
        if not template:
            raise ValueError("Base prompt card has an empty prompt.")
        merged = merge_prompt_parts(parts_from_scene(scene), parts)
        prompt, missing = fill_base_prompt(template, merged)
        return (prompt, template, ", ".join(missing), merged)


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_FillBasePrompt": FillBasePrompt,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_FillBasePrompt": "Fill Base Prompt",
}
