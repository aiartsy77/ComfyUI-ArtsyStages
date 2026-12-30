"""SAVE_LABELS property bags and hashing."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from .constants import PROPERTY_KEY_RE, TOKEN_RE
from .util import as_text


def labels_hash(payload: dict[str, Any]) -> str:
    """Return a short deterministic hash for a label payload."""
    encoded = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha1(encoded).hexdigest()[:6]


def empty_save_labels() -> dict[str, Any]:
    """Return an empty generic save-label payload."""
    return {"properties": {}}


def normalize_property_key(key: str) -> str:
    """Return a lowercase metadata key, or raise when the key is invalid."""
    text = as_text(key).lower().replace(" ", "_")
    if not PROPERTY_KEY_RE.match(text):
        raise ValueError(f"Save property key must be lowercase snake_case: {key}")
    return text


def format_property_value(value: Any) -> str:
    """Convert a metadata value to a PNG-safe string."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        text = f"{value:.6f}".rstrip("0").rstrip(".")
        return text or "0"
    return as_text(value)


def labels_properties(labels: dict[str, Any] | None) -> dict[str, str]:
    """Return generic metadata properties from old or new SAVE_LABELS payloads."""
    if not isinstance(labels, dict):
        return {}
    raw = labels.get("properties")
    if isinstance(raw, dict):
        return {str(key): format_property_value(value) for key, value in raw.items() if format_property_value(value)}
    tokens = labels.get("tokens")
    if isinstance(tokens, dict):
        return {str(key): format_property_value(value) for key, value in tokens.items() if format_property_value(value)}
    return {}


def copy_save_labels(labels: dict[str, Any] | None) -> dict[str, Any]:
    """Copy a SAVE_LABELS payload, creating an empty generic payload when missing."""
    if not isinstance(labels, dict):
        return empty_save_labels()
    copied = dict(labels)
    properties = labels_properties(labels)
    copied["properties"] = dict(properties)
    return copied


def add_save_property(labels: dict[str, Any] | None, key: str, value: Any) -> dict[str, Any]:
    """Return labels with one metadata property added or replaced."""
    payload = copy_save_labels(labels)
    name = normalize_property_key(key)
    text = format_property_value(value)
    properties = dict(payload.get("properties") or {})
    if text:
        properties[name] = text
    else:
        properties.pop(name, None)
    payload["properties"] = properties
    return payload


def render_generic_template(template: str, properties: dict[str, str]) -> str:
    """Fill `{token}` placeholders from generic save properties."""
    unknown = [name for name in TOKEN_RE.findall(template or "") if name not in properties]
    if unknown:
        raise ValueError(f"Unknown save property token(s): {', '.join(unknown)}")

    def replace(match: re.Match[str]) -> str:
        return as_text(properties.get(match.group(1)))

    return TOKEN_RE.sub(replace, template or "")