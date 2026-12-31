"""Shared helpers for card favorite path matching and updates."""

from __future__ import annotations

from pathlib import Path

from .config import PACK_ROOT

FAVORITES_DATA_DIR = PACK_ROOT / "data" / "favorites"
ILLUSTRIOUS_FAVORITES_STORE = "illustrious"
GENERIC_FAVORITES_STORE = "generic"
KREA2_FAVORITES_STORE = "krea2"
MINIMAX_H3_IMAGE_FAVORITES_STORE = "minimax_h3_image"


def favorites_store_for_type_key(type_key: str) -> str:
    """Return the favorites/ subfolder name for a card library or profile key."""
    key = (type_key or "").strip()
    if key == "minimax_h3" or key.startswith("minimax_h3_image"):
        return MINIMAX_H3_IMAGE_FAVORITES_STORE
    if key == "krea2" or key.startswith("krea2_"):
        return KREA2_FAVORITES_STORE
    if key == "generic" or key.startswith("generic_"):
        return GENERIC_FAVORITES_STORE
    return ILLUSTRIOUS_FAVORITES_STORE


def card_favorites_json_path(store: str, favorites_file: str) -> Path:
    """Return the on-disk path for a favorites JSON file under data/favorites/<store>/."""
    name = (favorites_file or "").strip()
    if not name:
        raise ValueError("favorites_file is required")
    folder = (store or ILLUSTRIOUS_FAVORITES_STORE).strip()
    return FAVORITES_DATA_DIR / folder / name


def _legacy_favorites_candidates(store: str, favorites_file: str) -> list[Path]:
    """Older on-disk layouts tried in order when resolving reads."""
    name = (favorites_file or "").strip()
    folder = (store or ILLUSTRIOUS_FAVORITES_STORE).strip()
    return [
        PACK_ROOT / "data" / folder / name,
        PACK_ROOT / "data" / name,
    ]


def resolve_favorites_json_path(store: str, favorites_file: str) -> Path:
    """Return the canonical favorites path, preferring the newest layout on disk."""
    path = card_favorites_json_path(store, favorites_file)
    if path.is_file():
        return path
    for legacy in _legacy_favorites_candidates(store, favorites_file):
        if legacy.is_file():
            return legacy
    return path


def normalize_favorite_path(path: str) -> str:
    """Return a trimmed forward-slash favorite path."""
    return str(path or "").strip().replace("\\", "/")


def path_is_favorite(relative_path: str, favorites: set[str]) -> bool:
    """Return True when a listed card path matches a stored favorite."""
    wanted = normalize_favorite_path(relative_path)
    if not wanted:
        return False
    if wanted in favorites:
        return True
    lowered = wanted.casefold()
    return any(normalize_favorite_path(item).casefold() == lowered for item in favorites)


def update_favorite_paths(
    favorites: set[str],
    *,
    stored: str,
    relative_path: str,
    favorite: bool,
) -> set[str]:
    """Add or remove a card from the favorite set, matching path aliases."""
    aliases = {
        normalize_favorite_path(stored),
        normalize_favorite_path(relative_path),
    }
    aliases.discard("")
    alias_keys = {item.casefold() for item in aliases}
    updated = {
        normalize_favorite_path(item)
        for item in favorites
        if normalize_favorite_path(item) and normalize_favorite_path(item).casefold() not in alias_keys
    }
    if favorite:
        chosen = normalize_favorite_path(stored) or normalize_favorite_path(relative_path)
        if chosen:
            updated.add(chosen)
    return updated