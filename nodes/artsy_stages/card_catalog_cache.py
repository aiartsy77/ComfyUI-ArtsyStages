"""In-memory cache for card picker catalogs (YAML metadata only, no preview images)."""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import Any

from .favorites import path_is_favorite

_CATALOG_CACHE: dict[str, dict[str, Any]] = {}


def _sort_cards(cards: list[dict[str, Any]]) -> None:
    cards.sort(key=lambda item: (not item.get("favorite"), str(item.get("name", "")).lower(), str(item.get("path", "")).lower()))


def apply_favorites(payload: dict[str, Any], favorites: set[str]) -> dict[str, Any]:
    """Return a catalog copy with current favorite flags applied."""
    result = copy.deepcopy(payload)
    cards = result.get("cards")
    if not isinstance(cards, list):
        return result
    for card in cards:
        if isinstance(card, dict):
            card["favorite"] = path_is_favorite(str(card.get("path") or ""), favorites)
    _sort_cards(cards)
    return result


def patch_catalog_favorites(cache_prefix: str, favorites: set[str]) -> None:
    """Update favorite flags on cached catalogs without rereading card YAML."""
    for key, payload in _CATALOG_CACHE.items():
        if not key.startswith(cache_prefix):
            continue
        cards = payload.get("cards")
        if not isinstance(cards, list):
            continue
        for card in cards:
            if isinstance(card, dict):
                card["favorite"] = path_is_favorite(str(card.get("path") or ""), favorites)
        _sort_cards(cards)


def get_cached_catalog(
    cache_key: str,
    *,
    refresh: bool,
    build: Callable[[], dict[str, Any]],
) -> dict[str, Any]:
    """Return a cached catalog payload, building it once until invalidated or refreshed."""
    if refresh:
        _CATALOG_CACHE.pop(cache_key, None)
    if cache_key not in _CATALOG_CACHE:
        _CATALOG_CACHE[cache_key] = copy.deepcopy(build())
    return copy.deepcopy(_CATALOG_CACHE[cache_key])


def cached_catalog_list(
    cache_prefix: str,
    *,
    refresh: bool,
    build: Callable[[], dict[str, Any]],
    load_favorites: Callable[[], set[str]],
    variant: str = "",
) -> dict[str, Any]:
    """Build or reuse a cached catalog and merge live favorite state."""
    suffix = f":{variant}" if variant else ""
    cache_key = f"{cache_prefix}{suffix}"
    payload = get_cached_catalog(cache_key, refresh=refresh, build=build)
    return apply_favorites(payload, load_favorites())


def invalidate_catalog(cache_prefix: str) -> None:
    """Drop cached catalogs for one picker family (e.g. character_cards)."""
    keys = [key for key in _CATALOG_CACHE if key.startswith(cache_prefix)]
    for key in keys:
        _CATALOG_CACHE.pop(key, None)


def request_refresh_flag(query_value: Any) -> bool:
    """Parse ?refresh=1 from aiohttp query values."""
    text = str(query_value or "").strip().lower()
    return text in {"1", "true", "yes", "refresh"}