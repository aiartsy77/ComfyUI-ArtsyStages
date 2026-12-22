"""Pack configuration and card-directory path resolution."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import yaml

PACK_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = PACK_ROOT / "config.yaml"

DEFAULT_CONFIG: dict[str, Any] = {
    "paths": {
        "character_cards": "/cards/characters",
    },
}


def _deep_merge(defaults: dict[str, Any], loaded: Any) -> dict[str, Any]:
    """Overlay loaded mapping onto defaults without dropping unknown keys."""
    result = copy.deepcopy(defaults)
    if not isinstance(loaded, dict):
        return result
    for key, value in loaded.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = copy.deepcopy(value)
    return result


def load_config() -> dict[str, Any]:
    """Load config.yaml, filling missing keys from defaults."""
    if not CONFIG_PATH.is_file():
        return copy.deepcopy(DEFAULT_CONFIG)
    with CONFIG_PATH.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    return _deep_merge(DEFAULT_CONFIG, data if data is not None else {})


def resolve_user_path(raw: str) -> Path:
    """Resolve a user path as absolute-if-present, otherwise pack-relative."""
    text = (raw or "").strip()
    if not text:
        raise ValueError("Path is empty.")
    expanded = Path(text).expanduser()
    # Keep real absolute locations (including missing Windows drive paths).
    if expanded.is_absolute() and (expanded.exists() or bool(expanded.drive)):
        return expanded.resolve() if expanded.exists() else expanded
    # "/cards/characters" and "cards/characters" both live under the pack root.
    relative = text.lstrip("/\\")
    return (PACK_ROOT / relative).resolve()


def get_character_cards_path_setting() -> str:
    """Return the configured character cards path string."""
    config = load_config()
    paths = config.get("paths", {})
    raw = paths.get("character_cards", DEFAULT_CONFIG["paths"]["character_cards"])
    return str(raw)


def get_character_cards_dir() -> Path:
    """Return the configured character card directory, creating it if needed."""
    directory = resolve_user_path(get_character_cards_path_setting())
    directory.mkdir(parents=True, exist_ok=True)
    return directory
