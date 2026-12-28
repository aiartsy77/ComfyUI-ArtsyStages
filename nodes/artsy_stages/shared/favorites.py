"""Shared helpers for card favorite path matching and updates."""

from __future__ import annotations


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
