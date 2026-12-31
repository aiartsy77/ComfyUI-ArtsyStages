"""Catalog listing, delete, OpenPose resolve, and mtime tokens."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from ...shared.config import PACK_ROOT, get_openpose_dir
from ...shared.favorites import path_is_favorite, update_favorite_paths
from .cards import get_template_yaml, load_scene_card
from .constants import CARD_TYPES, FRAMING_TEMPLATE, VISIBLE_TEMPLATE
from .favorites import load_favorite_paths, save_favorite_paths
from .paths import list_scene_card_files, list_scene_card_folders, resolve_scene_card_path
from .registry import (
    card_type_info,
    empty_scene_card,
    get_scene_cards_dir,
    get_scene_cards_path_setting,
    scene_card_template_path,
)
from .util import as_text, posix_relative

def groups_using_scene_card(card_type: str, card_id: str) -> list[str]:
    """Return group card ids that list the given member id."""
    wanted = as_text(card_id)
    if not wanted:
        return []
    found: list[str] = []
    for relative_path in list_scene_card_files(card_type):
        try:
            card = load_scene_card(card_type, relative_path)
        except (OSError, ValueError, yaml.YAMLError):
            continue
        if card.get("kind") != "group":
            continue
        members = [as_text(member) for member in card.get("members") or []]
        if wanted in members:
            found.append(as_text(card.get("id")) or Path(relative_path).stem)
    found.sort(key=str.lower)
    return found


def delete_scene_card(card_type: str, relative_path: str) -> dict[str, Any]:
    """Delete a scene card file and drop it from favorites."""
    card_path = resolve_scene_card_path(card_type, relative_path)
    stored = posix_relative(card_path, get_scene_cards_dir(card_type))
    card_id = Path(stored).stem
    try:
        loaded = load_scene_card(card_type, stored)
        card_id = as_text(loaded.get("id")) or card_id
    except (OSError, ValueError, yaml.YAMLError):
        pass
    used_by = groups_using_scene_card(card_type, card_id)
    card_path.unlink()
    favorites = update_favorite_paths(
        load_favorite_paths(card_type),
        stored=stored,
        relative_path=relative_path,
        favorite=False,
    )
    save_favorite_paths(card_type, favorites)
    return {"path": stored, "id": card_id, "used_by": used_by}


def summarize_scene_card(card_type: str, relative_path: str) -> dict[str, Any]:
    """Return list metadata for one scene card, including invalid files."""
    favorites = load_favorite_paths(card_type)
    folder = str(Path(relative_path).parent.as_posix())
    if folder == ".":
        folder = ""
    summary: dict[str, Any] = {
        "path": relative_path,
        "filename": Path(relative_path).name,
        "folder": folder,
        "id": Path(relative_path).stem,
        "name": Path(relative_path).stem,
        "kind": "",
        "prompt": "",
        "tags": [],
        "favorite": path_is_favorite(relative_path, favorites),
        "error": "",
        "member_count": 0,
        "members": [],
        "override_perspective": False,
        "openpose": "",
        "lora": "",
        "zoom": 0,
        "facing": "",
        "visible": dict(VISIBLE_TEMPLATE),
        "framing": dict(FRAMING_TEMPLATE),
    }
    try:
        card = load_scene_card(card_type, relative_path)
        summary["id"] = str(card.get("id") or summary["id"])
        summary["name"] = str(card.get("name") or summary["name"])
        summary["kind"] = str(card.get("kind") or "")
        summary["prompt"] = str(card.get("prompt") or "")
        summary["tags"] = list(card.get("tags") or [])
        summary["members"] = list(card.get("members") or [])
        summary["member_count"] = len(summary["members"])
        summary["override_perspective"] = bool(card.get("override_perspective"))
        summary["openpose"] = str(card.get("openpose") or "")
        summary["lora"] = str(card.get("lora") or "")
        summary["zoom"] = int(card.get("zoom") or 0)
        summary["facing"] = str(card.get("facing") or "")
        if isinstance(card.get("visible"), dict):
            summary["visible"] = card["visible"]
        if isinstance(card.get("framing"), dict):
            summary["framing"] = card["framing"]
    except (OSError, ValueError, yaml.YAMLError) as exc:
        summary["error"] = str(exc)
    return summary


def _build_scene_catalog(card_type: str, *, include_template: bool) -> dict[str, Any]:
    info = card_type_info(card_type)
    cards = [summarize_scene_card(card_type, path) for path in list_scene_card_files(card_type)]
    cards.sort(key=lambda item: (not item["favorite"], item["name"].lower(), item["path"].lower()))
    openpose_dir = get_openpose_dir()
    return {
        "card_type": card_type,
        "configured_path": get_scene_cards_path_setting(card_type),
        "directory": str(get_scene_cards_dir(card_type)),
        "config_file": str(PACK_ROOT / "config.yaml"),
        "template_file": str(scene_card_template_path(card_type, info["template_file"])),
        "cards": cards,
        "folders": list_scene_card_folders(card_type),
        "template": empty_scene_card(card_type) if include_template else {},
        "template_yaml": get_template_yaml(card_type) if include_template else "",
        "openpose_configured": bool(openpose_dir),
        "kinds": sorted(info["kinds"]),
    }


def list_scene_cards(card_type: str, *, refresh: bool = False, include_template: bool = True) -> dict[str, Any]:
    """Return picker payload: cards, folders, and path configuration."""
    from ..shared.card_catalog_cache import cached_catalog_list

    return cached_catalog_list(
        f"scene_cards:{card_type}",
        refresh=refresh,
        build=lambda: _build_scene_catalog(card_type, include_template=include_template),
        load_favorites=lambda: load_favorite_paths(card_type),
        variant=f"tpl={int(include_template)}",
    )


def resolve_openpose_file(relative_path: str) -> Path | None:
    """Resolve an OpenPose image path inside the configured OpenPose directory."""
    raw = (relative_path or "").strip().replace("\\", "/")
    if not raw:
        return None
    base = get_openpose_dir()
    if base is None:
        return None
    image_path = (base / raw).resolve()
    if not image_path.is_relative_to(base.resolve()):
        raise ValueError(f"OpenPose path escapes the configured directory: {raw}")
    return image_path


def scene_cards_mtime_token() -> float:
    """Return a combined mtime token for all scene card files."""
    total = 0.0
    for card_type in CARD_TYPES:
        directory = get_scene_cards_dir(card_type)
        for relative_path in list_scene_card_files(card_type):
            try:
                total += (directory / relative_path).stat().st_mtime
            except OSError:
                continue
    return total
