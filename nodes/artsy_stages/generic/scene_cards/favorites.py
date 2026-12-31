"""Favorite paths for scene card pickers."""

from __future__ import annotations

import json
from pathlib import Path

from ...shared.favorites import (
    card_favorites_json_path,
    favorites_store_for_type_key,
    path_is_favorite,
    resolve_favorites_json_path,
    update_favorite_paths,
)
from .paths import resolve_scene_card_path
from .registry import card_type_info, get_scene_cards_dir
from .util import posix_relative

def favorites_path(card_type: str) -> Path:
    """Return the favorites JSON path for a scene card type."""
    info = card_type_info(card_type)
    store = favorites_store_for_type_key(card_type)
    return resolve_favorites_json_path(store, info["favorites_file"])


def load_favorite_paths(card_type: str) -> set[str]:
    """Load favorite card paths from disk."""
    info = card_type_info(card_type)
    store = favorites_store_for_type_key(card_type)
    path = resolve_favorites_json_path(store, info["favorites_file"])
    if not path.is_file():
        return set()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return set()
    if not isinstance(data, list):
        return set()
    return {str(item).replace("\\", "/") for item in data if str(item).strip()}


def save_favorite_paths(card_type: str, paths: set[str]) -> None:
    """Persist favorite card paths."""
    info = card_type_info(card_type)
    store = favorites_store_for_type_key(card_type)
    path = card_favorites_json_path(store, info["favorites_file"])
    path.parent.mkdir(parents=True, exist_ok=True)
    ordered = sorted(paths, key=str.lower)
    path.write_text(json.dumps(ordered, indent=2) + "\n", encoding="utf-8")


def set_scene_card_favorite(card_type: str, relative_path: str, favorite: bool) -> bool:
    """Mark or unmark a scene card as favorite. Returns the stored favorite state."""
    card_path = resolve_scene_card_path(card_type, relative_path)
    stored = posix_relative(card_path, get_scene_cards_dir(card_type))
    favorites = update_favorite_paths(
        load_favorite_paths(card_type),
        stored=stored,
        relative_path=relative_path,
        favorite=favorite,
    )
    save_favorite_paths(card_type, favorites)
    return path_is_favorite(stored, favorites)
