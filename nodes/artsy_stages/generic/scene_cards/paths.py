"""List and resolve scene card file paths."""

from __future__ import annotations

from pathlib import Path

from .constants import CARD_EXTENSIONS, SAFE_SEGMENT
from .registry import card_type_info, get_scene_cards_dir
from .util import posix_relative

def list_scene_card_files(card_type: str) -> list[str]:
    """Return YAML card paths from the configured directory, including subfolders."""
    directory = get_scene_cards_dir(card_type).resolve()
    names = [
        posix_relative(path, directory)
        for path in directory.rglob("*")
        if path.is_file() and path.suffix.lower() in CARD_EXTENSIONS
    ]
    names.sort(key=str.lower)
    return names


def list_scene_card_folders(card_type: str) -> list[str]:
    """Return subfolder paths under a scene cards directory."""
    directory = get_scene_cards_dir(card_type).resolve()
    folders = [
        posix_relative(path, directory)
        for path in directory.rglob("*")
        if path.is_dir()
    ]
    folders.sort(key=str.lower)
    return folders


def resolve_scene_card_path(
    card_type: str,
    relative_path: str,
    *,
    must_exist: bool = True,
) -> Path:
    """Resolve a card path inside the configured scene cards directory."""
    raw = (relative_path or "").strip().replace("\\", "/")
    label = card_type_info(card_type)["label"]
    if not raw:
        raise ValueError(f"{label.capitalize()} card path is empty.")
    cards_dir = get_scene_cards_dir(card_type).resolve()
    card_path = (cards_dir / raw).resolve()
    if not card_path.is_relative_to(cards_dir):
        raise ValueError(f"{label.capitalize()} card path escapes the cards directory: {raw}")
    if card_path.suffix.lower() not in CARD_EXTENSIONS:
        raise ValueError(f"{label.capitalize()} cards must use a .yaml or .yml extension.")
    if must_exist and not card_path.is_file():
        raise FileNotFoundError(f"{label.capitalize()} card not found: {card_path}")
    return card_path


def sanitize_scene_card_relative_path(folder: str, filename: str) -> str:
    """Build a safe relative card path from a folder and filename."""
    raw_name = Path((filename or "").strip()).name
    if not raw_name:
        raise ValueError("Card filename is empty.")
    stem = Path(raw_name).stem.strip()
    suffix = Path(raw_name).suffix.lower() or ".yaml"
    if suffix not in CARD_EXTENSIONS:
        raise ValueError("Cards must use a .yaml or .yml extension.")
    safe_stem = SAFE_SEGMENT.sub("_", stem).strip(" ._")
    if not safe_stem:
        raise ValueError("Card filename is invalid.")
    parts: list[str] = []
    for segment in (folder or "").replace("\\", "/").split("/"):
        cleaned = SAFE_SEGMENT.sub("_", segment.strip()).strip(" ._")
        if cleaned in {"", ".", ".."}:
            continue
        parts.append(cleaned)
    parts.append(f"{safe_stem}{suffix}")
    return "/".join(parts)


def sanitize_card_id(value: str) -> str:
    """Normalize a card id."""
    cleaned = SAFE_ID.sub("_", (value or "").strip()).strip(" ._")
    if not cleaned:
        raise ValueError("Card id is empty.")
    return cleaned
