"""Illustrious and generic path/filename templates."""

from __future__ import annotations

import re

from .constants import ALLOWED_TOKENS, TOKEN_RE
from .util import as_text, filename_stem, first_lora_name, sanitize_segment


def derive_generic_save_tokens(properties: dict[str, str]) -> dict[str, str]:
    """Add sanitized path tokens, including the combined Krea 2 look tag."""
    tokens = dict(properties)
    checkpoint = filename_stem(tokens.get("checkpoint") or "", "checkpoint")
    style_lora = filename_stem(
        tokens.get("style_lora") or tokens.get("style") or "",
        "vanilla",
    )
    style_prompt = filename_stem(
        tokens.get("style_prompt") or tokens.get("style_prompt_key") or "",
        "none",
    )
    character_lora = filename_stem(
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
    prompt_raw = as_text(tokens.get("prompt") or "")
    tokens["prompt_key"] = sanitize_segment(filename_stem(prompt_raw[:240], "prompt"), "prompt")
    return tokens


def render_template(template: str, tokens: dict[str, str]) -> str:
    """Fill `{token}` placeholders and reject unknown names."""
    unknown = [name for name in TOKEN_RE.findall(template or "") if name not in ALLOWED_TOKENS]
    if unknown:
        raise ValueError(f"Unknown save template token(s): {', '.join(unknown)}")

    def replace(match: re.Match[str]) -> str:
        return as_text(tokens.get(match.group(1)))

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