"""Substrate and style LoRA card loading, saving, listing, and selection nodes."""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from typing import Any

import yaml

from ..shared.config import (
    PACK_ROOT,
    get_card_template_path,
    get_configured_dir,
    get_path_setting,
    get_style_lora_quick_filter_tags,
)
from ..shared.favorites import (
    card_favorites_json_path,
    favorites_store_for_type_key,
    path_is_favorite,
    resolve_favorites_json_path,
    update_favorite_paths,
)
from .loras import (
    STYLE_TRIGGER_PLACEMENTS,
    empty_lora_stack,
    format_lora_tag,
    make_lora_entry,
    parse_lora_tags,
    strip_lora_tags,
)

CARD_EXTENSIONS = {".yaml", ".yml"}
NONE_SUBSTRATE_CHOICE = "None"
_SAFE_SEGMENT = re.compile(r"[^A-Za-z0-9._ -]+")
_SAFE_ID = re.compile(r"[^A-Za-z0-9._-]+")

SUBSTRATE_TEMPLATE: dict[str, Any] = {
    "id": "",
    "name": "",
    "entries": [],
    "tags": [],
    "notes": "",
}

STYLE_TEMPLATE: dict[str, Any] = {
    "id": "",
    "name": "",
    "lora": "",
    "creator": "",
    "path": "",
    "trigger": "",
    "preview": "",
    "weight": 1.0,
    "tags": [],
    "notes": "",
}

CARD_TYPES: dict[str, dict[str, Any]] = {
    "substrate": {
        "path_key": "substrate_cards",
        "template_file": "substrate_card.yaml",
        "label": "substrate",
        "favorites_file": "substrate_card_favorites.json",
    },
    "style": {
        "path_key": "style_cards",
        "template_file": "style_card.yaml",
        "label": "style",
        "favorites_file": "style_card_favorites.json",
    },
    "krea2_style": {
        "path_key": "krea2_style_cards",
        "template_file": "style_card.yaml",
        "label": "Krea 2 style",
        "favorites_file": "krea2_style_card_favorites.json",
    },
    "minimax_h3_image_style": {
        "path_key": "minimax_h3_image_style_cards",
        "template_file": "style_card.yaml",
        "label": "MiniMax H3 style",
        "favorites_file": "minimax_h3_image_style_card_favorites.json",
    },
}


def _as_text(value: Any) -> str:
    """Coerce a YAML scalar to a stripped string."""
    if value is None:
        return ""
    return str(value).strip()


def _as_float(value: Any, default: float = 1.0) -> float:
    """Coerce a YAML scalar to float."""
    if isinstance(value, bool) or value is None or value == "":
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _as_str_list(value: Any) -> list[str]:
    """Coerce a list or comma-separated string to unique non-empty strings."""
    items: list[str] = []
    if isinstance(value, str):
        raw_items = [part.strip() for part in value.split(",")]
    elif isinstance(value, list):
        raw_items = [_as_text(item) for item in value]
    else:
        raw_items = []
    seen: set[str] = set()
    for item in raw_items:
        if not item or item in seen:
            continue
        seen.add(item)
        items.append(item)
    return items


def _posix_relative(path: Path, root: Path) -> str:
    """Return a forward-slash path relative to the cards directory."""
    return path.resolve().relative_to(root.resolve()).as_posix()


def _safe_mtime(path: Path) -> float:
    """Return file mtime or 0.0 when the path is missing or unreadable."""
    try:
        return path.stat().st_mtime if path.is_file() else 0.0
    except OSError:
        return 0.0


def card_type_info(card_type: str) -> dict[str, Any]:
    """Return metadata for a substrate or style card type."""
    if card_type not in CARD_TYPES:
        raise ValueError(f"Unknown card type: {card_type}")
    return CARD_TYPES[card_type]


def is_style_lora_card_type(card_type: str) -> bool:
    """Return True for single-LoRA style card libraries."""
    return card_type in {"style", "krea2_style", "minimax_h3_image_style"}


def resolve_style_card_preview_image(card_type: str, relative_path: str) -> Path:
    """Return a preview image path from the card YAML or the referenced LoRA."""
    from ..shared.lora_library import resolve_lora_preview

    card = load_style_card(card_type, relative_path)
    if not is_style_lora_card_type(card_type):
        raise ValueError("Preview images are only supported for style LoRA cards.")
    preview = _as_text(card.get("preview"))
    if preview:
        path = Path(preview).expanduser()
        if path.is_file():
            return path.resolve()
    lora = _as_text(card.get("path"))
    if lora:
        return resolve_lora_preview(lora)
    raise FileNotFoundError(f"No preview image for style card: {relative_path}")


def get_style_cards_dir(card_type: str) -> Path:
    """Return the configured directory for a substrate or style card type."""
    return get_configured_dir(card_type_info(card_type)["path_key"])


def get_style_cards_path_setting(card_type: str) -> str:
    """Return the configured path string for a substrate or style card type."""
    return get_path_setting(card_type_info(card_type)["path_key"])


def empty_style_card(card_type: str) -> dict[str, Any]:
    """Return an empty substrate or style card."""
    if card_type == "substrate":
        return copy.deepcopy(SUBSTRATE_TEMPLATE)
    if is_style_lora_card_type(card_type):
        return copy.deepcopy(STYLE_TEMPLATE)
    raise ValueError(f"Unknown card type: {card_type}")


def is_none_substrate_choice(value: Any) -> bool:
    """Return True when a substrate picker value means no substrate LoRAs."""
    text = _as_text(value)
    return not text or text.casefold() == NONE_SUBSTRATE_CHOICE.casefold()


def none_substrate_card() -> dict[str, Any]:
    """Return a substrate card that applies no LoRAs."""
    card = empty_style_card("substrate")
    card["id"] = "none"
    card["name"] = NONE_SUBSTRATE_CHOICE
    return card


def load_substrate_card_choice(value: str) -> dict[str, Any]:
    """Load a substrate card, or return the empty None card."""
    if is_none_substrate_choice(value):
        return none_substrate_card()
    return load_style_card("substrate", value)


def parse_lora_identity(value: Any, default_weight: float = 1.0) -> tuple[str, float]:
    """Return a LoRA name and weight from a filename or <lora:...> tag."""
    text = _as_text(value)
    if not text:
        return "", default_weight
    tags = parse_lora_tags(text)
    if tags:
        return tags[0]["name"], float(tags[0]["model_weight"])
    return text, default_weight


def _normalize_entry(raw: Any) -> dict[str, Any] | None:
    """Normalize one substrate LoRA entry from a mapping or mixed tag string."""
    if isinstance(raw, str):
        name, weight = parse_lora_identity(raw, 1.0)
        trigger = strip_lora_tags(raw)
        if not name:
            return None
        return {"lora": name, "weight": weight, "trigger": trigger}
    if not isinstance(raw, dict):
        return None
    source = raw.get("lora") or raw.get("tag") or raw.get("name") or ""
    parsed_name, parsed_weight = parse_lora_identity(source, 1.0)
    name = parsed_name or _as_text(raw.get("lora"))
    if not name:
        return None
    weight = _as_float(raw.get("weight"), parsed_weight)
    trigger = _as_text(raw.get("trigger") or raw.get("prompt"))
    return {"lora": name, "weight": weight, "trigger": trigger}


def normalize_style_card(card_type: str, loaded: dict[str, Any], *, fallback_id: str = "") -> dict[str, Any]:
    """Fill defaults and coerce a loaded mapping into a complete substrate or style card."""
    source = loaded if isinstance(loaded, dict) else {}
    card = empty_style_card(card_type)
    card_id = _as_text(source.get("id")) or fallback_id
    card["id"] = card_id
    card["name"] = _as_text(source.get("name")) or card_id
    card["tags"] = _as_str_list(source.get("tags"))
    card["notes"] = _as_text(source.get("notes"))
    if is_style_lora_card_type(card_type):
        raw_lora = source.get("lora") or source.get("tag") or source.get("path") or ""
        name, parsed_weight = parse_lora_identity(raw_lora, 1.0)
        card["lora"] = name
        card["creator"] = _as_text(source.get("creator"))
        card["path"] = _as_text(source.get("path")).replace("\\", "/")
        card["trigger"] = _as_text(source.get("trigger"))
        card["preview"] = _as_text(source.get("preview")).replace("\\", "/")
        card["weight"] = _as_float(source.get("weight"), parsed_weight)
        if not card["lora"] and card["path"]:
            card["lora"] = Path(card["path"]).stem
        return card

    entries: list[dict[str, Any]] = []
    raw_entries = source.get("entries")
    if isinstance(raw_entries, list):
        for item in raw_entries:
            entry = _normalize_entry(item)
            if entry:
                entries.append(entry)
    elif _as_text(source.get("prompt")):
        for line in _as_text(source.get("prompt")).splitlines():
            entry = _normalize_entry(line)
            if entry:
                entries.append(entry)
    card["entries"] = entries
    return card


def _yaml_scalar(value: Any) -> str:
    """Dump a scalar with stable quoting."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        text = f"{value:.4f}".rstrip("0").rstrip(".")
        return text or "0"
    dumped = yaml.safe_dump(
        "" if value is None else str(value),
        default_style='"',
        allow_unicode=True,
        width=1000,
    ).strip()
    return dumped


def _yaml_list(name: str, items: list[str], indent: int = 0) -> list[str]:
    """Dump a string list, using [] when empty."""
    pad = " " * indent
    if not items:
        return [f"{pad}{name}: []"]
    lines = [f"{pad}{name}:"]
    for item in items:
        lines.append(f"{pad}  - {_yaml_scalar(item)}")
    return lines


def dump_style_card(card_type: str, card: dict[str, Any]) -> str:
    """Serialize a substrate or style card in the pack template layout."""
    normalized = normalize_style_card(card_type, card, fallback_id=_as_text(card.get("id")))
    lines = [
        f"id: {_yaml_scalar(normalized['id'])}",
        f"name: {_yaml_scalar(normalized['name'])}",
    ]
    if is_style_lora_card_type(card_type):
        lines.extend(
            [
                f"lora: {_yaml_scalar(normalized['lora'])}",
                f"creator: {_yaml_scalar(normalized.get('creator') or '')}",
                f"path: {_yaml_scalar(normalized.get('path') or '')}",
                f"trigger: {_yaml_scalar(normalized.get('trigger') or '')}",
                f"preview: {_yaml_scalar(normalized.get('preview') or '')}",
                f"weight: {_yaml_scalar(float(normalized['weight']))}",
            ]
        )
    else:
        entries = normalized.get("entries") or []
        if not entries:
            lines.append("entries: []")
        else:
            lines.append("entries:")
            for entry in entries:
                lines.append(f"  - lora: {_yaml_scalar(entry['lora'])}")
                lines.append(f"    weight: {_yaml_scalar(float(entry['weight']))}")
                lines.append(f"    trigger: {_yaml_scalar(entry.get('trigger') or '')}")
    lines.extend(_yaml_list("tags", normalized.get("tags") or []))
    lines.append(f"notes: {_yaml_scalar(normalized['notes'])}")
    return "\n".join(lines) + "\n"


def get_template_yaml(card_type: str) -> str:
    """Return the substrate or style card template YAML text."""
    template_path = get_card_template_path(card_type_info(card_type)["template_file"])
    if template_path.is_file():
        return template_path.read_text(encoding="utf-8")
    return dump_style_card(card_type, empty_style_card(card_type))


def list_style_card_files(card_type: str) -> list[str]:
    """Return YAML card paths from the configured directory, including subfolders."""
    directory = get_style_cards_dir(card_type).resolve()
    names = [
        _posix_relative(path, directory)
        for path in directory.rglob("*")
        if path.is_file() and path.suffix.lower() in CARD_EXTENSIONS
    ]
    names.sort(key=str.lower)
    return names


def list_style_card_folders(card_type: str) -> list[str]:
    """Return subfolder paths under a substrate or style cards directory."""
    directory = get_style_cards_dir(card_type).resolve()
    folders = [
        _posix_relative(path, directory)
        for path in directory.rglob("*")
        if path.is_dir()
    ]
    folders.sort(key=str.lower)
    return folders


def resolve_style_card_path(
    card_type: str,
    relative_path: str,
    *,
    must_exist: bool = True,
) -> Path:
    """Resolve a card path inside the configured substrate or style cards directory."""
    raw = (relative_path or "").strip().replace("\\", "/")
    label = card_type_info(card_type)["label"]
    if not raw:
        raise ValueError(f"{label.capitalize()} card path is empty.")
    cards_dir = get_style_cards_dir(card_type).resolve()
    card_path = (cards_dir / raw).resolve()
    if not card_path.is_relative_to(cards_dir):
        raise ValueError(f"{label.capitalize()} card path escapes the cards directory: {raw}")
    if card_path.suffix.lower() not in CARD_EXTENSIONS:
        raise ValueError(f"{label.capitalize()} cards must use a .yaml or .yml extension.")
    if must_exist and not card_path.is_file():
        raise FileNotFoundError(f"{label.capitalize()} card not found: {card_path}")
    return card_path


def sanitize_style_card_relative_path(folder: str, filename: str) -> str:
    """Build a safe relative card path from a folder and filename."""
    raw_name = Path((filename or "").strip()).name
    if not raw_name:
        raise ValueError("Card filename is empty.")
    stem = Path(raw_name).stem.strip()
    suffix = Path(raw_name).suffix.lower() or ".yaml"
    if suffix not in CARD_EXTENSIONS:
        raise ValueError("Cards must use a .yaml or .yml extension.")
    safe_stem = _SAFE_SEGMENT.sub("_", stem).strip(" ._")
    if not safe_stem:
        raise ValueError("Card filename is invalid.")
    parts: list[str] = []
    for segment in (folder or "").replace("\\", "/").split("/"):
        cleaned = _SAFE_SEGMENT.sub("_", segment.strip()).strip(" ._")
        if cleaned in {"", ".", ".."}:
            continue
        parts.append(cleaned)
    parts.append(f"{safe_stem}{suffix}")
    return "/".join(parts)


def sanitize_card_id(value: str) -> str:
    """Normalize a card id."""
    cleaned = _SAFE_ID.sub("_", (value or "").strip()).strip(" ._")
    if not cleaned:
        raise ValueError("Card id is empty.")
    return cleaned


def _read_yaml_mapping(card_path: Path) -> dict[str, Any]:
    """Read a YAML mapping from disk, treating empty files as empty cards."""
    with card_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValueError(f"Card must be a YAML mapping: {card_path}")
    return data


def parse_style_card_yaml(yaml_text: str) -> dict[str, Any]:
    """Parse YAML text and require a mapping."""
    try:
        data = yaml.safe_load(yaml_text) if (yaml_text or "").strip() else {}
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid YAML: {exc}") from exc
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise ValueError("Card YAML must be a mapping.")
    return data


def load_style_card(card_type: str, filename: str | Path) -> dict[str, Any]:
    """Load a substrate or style card YAML file and fill missing keys."""
    card_path = resolve_style_card_path(card_type, str(filename))
    loaded = _read_yaml_mapping(card_path)
    return normalize_style_card(card_type, loaded, fallback_id=card_path.stem)


def read_style_card_text(card_type: str, relative_path: str) -> str:
    """Return the raw YAML text of a substrate or style card."""
    return resolve_style_card_path(card_type, relative_path).read_text(encoding="utf-8")


def index_style_cards(card_type: str) -> dict[str, dict[str, Any]]:
    """Index cards of one type by id. Duplicate ids raise an error."""
    index: dict[str, dict[str, Any]] = {}
    duplicates: dict[str, list[str]] = {}
    for relative_path in list_style_card_files(card_type):
        try:
            card = load_style_card(card_type, relative_path)
        except (OSError, ValueError, yaml.YAMLError):
            continue
        card_id = _as_text(card.get("id"))
        if not card_id:
            continue
        if card_id in index:
            duplicates.setdefault(card_id, [index[card_id]["_path"]]).append(relative_path)
            continue
        stored = copy.deepcopy(card)
        stored["_path"] = relative_path
        index[card_id] = stored
    if duplicates:
        details = ", ".join(
            f"{card_id} ({', '.join(paths)})" for card_id, paths in sorted(duplicates.items())
        )
        raise ValueError(f"Duplicate {card_type} card ids: {details}")
    return index


def find_style_card_by_id(card_type: str, card_id: str) -> dict[str, Any]:
    """Load one substrate or style card by id."""
    wanted = _as_text(card_id)
    if not wanted:
        raise ValueError(f"{card_type.capitalize()} card id is empty.")
    index = index_style_cards(card_type)
    card = index.get(wanted)
    if card is None:
        raise FileNotFoundError(f"{card_type.capitalize()} card id not found: {wanted}")
    return card


def validate_style_card(
    card_type: str,
    card: dict[str, Any],
    *,
    relative_path: str = "",
) -> dict[str, Any]:
    """Normalize and validate a substrate or style card before saving."""
    normalized = normalize_style_card(card_type, card, fallback_id=Path(relative_path).stem)
    normalized["id"] = sanitize_card_id(normalized["id"] or Path(relative_path).stem)
    if not normalized["name"]:
        normalized["name"] = normalized["id"]
    index: dict[str, dict[str, Any]] = {}
    try:
        index = index_style_cards(card_type)
    except ValueError:
        for path in list_style_card_files(card_type):
            try:
                existing = load_style_card(card_type, path)
            except (OSError, ValueError, yaml.YAMLError):
                continue
            existing_id = _as_text(existing.get("id"))
            if existing_id and existing_id not in index:
                stored = copy.deepcopy(existing)
                stored["_path"] = path
                index[existing_id] = stored
    current_path = relative_path.replace("\\", "/")
    for existing_id, existing in index.items():
        if existing_id == normalized["id"] and existing.get("_path") != current_path:
            raise ValueError(
                f"{card_type.capitalize()} id '{normalized['id']}' is already used by {existing.get('_path')}."
            )
    if is_style_lora_card_type(card_type):
        if not normalized["lora"]:
            raise ValueError("Style cards need a LoRA name or tag.")
        return normalized
    if not normalized["entries"]:
        raise ValueError("Substrate cards need at least one LoRA entry.")
    return normalized


def save_style_card_yaml(
    card_type: str,
    relative_path: str,
    yaml_text: str,
    *,
    overwrite: bool = False,
) -> str:
    """Validate and write card YAML, preserving the pasted text after validation."""
    parsed = parse_style_card_yaml(yaml_text)
    card_path = resolve_style_card_path(card_type, relative_path, must_exist=False)
    stored_path = (
        _posix_relative(card_path, get_style_cards_dir(card_type))
        if card_path.exists()
        else relative_path.replace("\\", "/")
    )
    validate_style_card(card_type, parsed, relative_path=stored_path)
    if card_path.exists() and not overwrite:
        raise FileExistsError(f"Card already exists: {relative_path}")
    card_path.parent.mkdir(parents=True, exist_ok=True)
    text = yaml_text if yaml_text.endswith("\n") else f"{yaml_text}\n"
    card_path.write_text(text, encoding="utf-8")
    return _posix_relative(card_path, get_style_cards_dir(card_type))


def save_style_card(
    card_type: str,
    relative_path: str,
    card: dict[str, Any],
    *,
    overwrite: bool = False,
) -> str:
    """Write a normalized substrate or style card YAML file and return its relative path."""
    if not isinstance(card, dict):
        raise ValueError("Card data must be a mapping.")
    card_path = resolve_style_card_path(card_type, relative_path, must_exist=False)
    stored_path = relative_path.replace("\\", "/")
    normalized = validate_style_card(card_type, card, relative_path=stored_path)
    if card_path.exists() and not overwrite:
        raise FileExistsError(f"Card already exists: {relative_path}")
    card_path.parent.mkdir(parents=True, exist_ok=True)
    card_path.write_text(dump_style_card(card_type, normalized), encoding="utf-8")
    return _posix_relative(card_path, get_style_cards_dir(card_type))


def favorites_path(card_type: str) -> Path:
    """Return the favorites JSON path for a substrate or style card type."""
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


def set_style_card_favorite(card_type: str, relative_path: str, favorite: bool) -> bool:
    """Mark or unmark a card as favorite. Returns the stored favorite state."""
    card_path = resolve_style_card_path(card_type, relative_path)
    stored = _posix_relative(card_path, get_style_cards_dir(card_type))
    favorites = update_favorite_paths(
        load_favorite_paths(card_type),
        stored=stored,
        relative_path=relative_path,
        favorite=favorite,
    )
    save_favorite_paths(card_type, favorites)
    return path_is_favorite(stored, favorites)


def delete_style_card(card_type: str, relative_path: str) -> dict[str, Any]:
    """Delete a substrate or style card file and drop it from favorites."""
    card_path = resolve_style_card_path(card_type, relative_path)
    stored = _posix_relative(card_path, get_style_cards_dir(card_type))
    card_id = Path(stored).stem
    try:
        loaded = load_style_card(card_type, stored)
        card_id = _as_text(loaded.get("id")) or card_id
    except (OSError, ValueError, yaml.YAMLError):
        pass
    card_path.unlink()
    favorites = update_favorite_paths(
        load_favorite_paths(card_type),
        stored=stored,
        relative_path=relative_path,
        favorite=False,
    )
    save_favorite_paths(card_type, favorites)
    return {"path": stored, "id": card_id}


def summarize_style_card(card_type: str, relative_path: str) -> dict[str, Any]:
    """Return list metadata for one substrate or style card, including invalid files."""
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
        "tags": [],
        "favorite": path_is_favorite(relative_path, favorites),
        "error": "",
        "lora": "",
        "creator": "",
        "lora_path": "",
        "trigger": "",
        "preview": "",
        "weight": 1.0,
        "entries": [],
        "prompt": "",
        "card_mtime": 0.0,
        "lora_mtime": 0.0,
    }
    try:
        summary["card_mtime"] = _safe_mtime(resolve_style_card_path(card_type, relative_path))
    except OSError:
        summary["card_mtime"] = 0.0
    try:
        card = load_style_card(card_type, relative_path)
        summary["id"] = str(card.get("id") or summary["id"])
        summary["name"] = str(card.get("name") or summary["name"])
        summary["tags"] = list(card.get("tags") or [])
        if is_style_lora_card_type(card_type):
            summary["lora"] = str(card.get("lora") or "")
            summary["creator"] = str(card.get("creator") or "")
            summary["lora_path"] = str(card.get("path") or "")
            summary["trigger"] = str(card.get("trigger") or "")
            summary["preview"] = str(card.get("preview") or "")
            summary["weight"] = float(card.get("weight") or 1.0)
            summary["prompt"] = format_lora_tag(summary["lora"], summary["weight"], summary["weight"])
            lora_rel = _as_text(card.get("path"))
            if lora_rel:
                from ..shared.lora_library import resolve_lora_path

                try:
                    summary["lora_mtime"] = _safe_mtime(resolve_lora_path(lora_rel))
                except (OSError, ValueError, FileNotFoundError):
                    summary["lora_mtime"] = 0.0
        else:
            summary["entries"] = list(card.get("entries") or [])
            summary["prompt"] = substrate_prompt_text(card)
    except (OSError, ValueError, yaml.YAMLError) as exc:
        summary["error"] = str(exc)
    return summary


def _build_style_catalog(card_type: str, *, include_template: bool) -> dict[str, Any]:
    info = card_type_info(card_type)
    cards = [summarize_style_card(card_type, path) for path in list_style_card_files(card_type)]
    cards.sort(key=lambda item: (item["name"].lower(), item["path"].lower()))
    return {
        "card_type": card_type,
        "configured_path": get_style_cards_path_setting(card_type),
        "directory": str(get_style_cards_dir(card_type)),
        "config_file": str(PACK_ROOT / "config.yaml"),
        "template_file": str(get_card_template_path(info["template_file"])),
        "cards": cards,
        "folders": list_style_card_folders(card_type),
        "template": empty_style_card(card_type) if include_template else {},
        "template_yaml": get_template_yaml(card_type) if include_template else "",
        "quick_filter_tags": get_style_lora_quick_filter_tags(),
    }


def list_style_cards(card_type: str, *, refresh: bool = False, include_template: bool = True) -> dict[str, Any]:
    """Return picker payload: cards, folders, and path configuration."""
    from ..shared.card_catalog_cache import cached_catalog_list

    quick_tags_key = ",".join(get_style_lora_quick_filter_tags())
    return cached_catalog_list(
        f"style_cards:{card_type}",
        refresh=refresh,
        build=lambda: _build_style_catalog(card_type, include_template=include_template),
        load_favorites=lambda: load_favorite_paths(card_type),
        variant=f"tpl={int(include_template)}|qft={quick_tags_key}",
    )


def substrate_prompt_text(card: dict[str, Any] | None) -> str:
    """Return the mixed LoRA tags and trigger words for a substrate card."""
    if not isinstance(card, dict):
        return ""
    lines: list[str] = []
    for entry in card.get("entries") or []:
        if not isinstance(entry, dict):
            continue
        name = _as_text(entry.get("lora"))
        if not name:
            continue
        weight = _as_float(entry.get("weight"), 1.0)
        trigger = _as_text(entry.get("trigger"))
        tag = format_lora_tag(name, weight, weight)
        lines.append(f"{tag} {trigger}".strip())
    return "\n".join(lines)


def apply_substrate_card(
    stack: dict[str, Any],
    card: dict[str, Any] | None,
) -> str:
    """Append substrate card LoRAs to a stack and return leftover trigger text."""
    if not isinstance(card, dict):
        return ""
    leftovers: list[str] = []
    entries = stack.setdefault("entries", [])
    for entry in card.get("entries") or []:
        if not isinstance(entry, dict):
            continue
        name = _as_text(entry.get("lora"))
        if not name:
            continue
        weight = _as_float(entry.get("weight"), 1.0)
        trigger = _as_text(entry.get("trigger"))
        entries.append(make_lora_entry("substrate", name, weight, weight, trigger))
        if trigger:
            leftovers.append(trigger)
    return ", ".join(leftovers)


def parse_style_selection(raw: str | dict[str, Any] | list[Any] | None) -> list[dict[str, Any]]:
    """Parse a style selection widget value into id/weight pairs."""
    data: Any = raw
    if isinstance(raw, str):
        text = raw.strip()
        if not text:
            return []
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Style selection must be JSON: {exc}") from exc
    if isinstance(data, dict):
        data = data.get("entries") or data.get("styles") or []
    if not isinstance(data, list):
        raise ValueError("Style selection must be a JSON list.")
    parsed: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in data:
        if isinstance(item, str):
            card_id = _as_text(item)
            weight = None
        elif isinstance(item, dict):
            card_id = _as_text(item.get("id") or item.get("path"))
            weight = item.get("weight")
        else:
            continue
        if not card_id or card_id in seen:
            continue
        seen.add(card_id)
        parsed.append({"id": card_id, "weight": None if weight is None else _as_float(weight, 1.0)})
    return parsed


def resolve_style_selection(
    raw: str | dict[str, Any] | list[Any] | None,
    *,
    card_type: str = "style",
) -> dict[str, Any]:
    """Resolve selected style cards and per-item weights into a STYLE_SELECTION object."""
    entries: list[dict[str, Any]] = []
    for item in parse_style_selection(raw):
        card_id = item["id"]
        try:
            card = find_style_card_by_id(card_type, card_id)
        except (FileNotFoundError, ValueError):
            # Allow a stored relative path when the id lookup misses.
            card = load_style_card(
                card_type,
                card_id if card_id.endswith((".yaml", ".yml")) else f"{card_id}.yaml",
            )
        weight = card["weight"] if item["weight"] is None else float(item["weight"])
        lora_name = _as_text(card.get("path")) or _as_text(card.get("lora"))
        entries.append(
            {
                "id": _as_text(card.get("id")),
                "name": _as_text(card.get("name")) or _as_text(card.get("id")),
                "lora": lora_name,
                "creator": _as_text(card.get("creator")),
                "path": _as_text(card.get("path")),
                "trigger": _as_text(card.get("trigger")),
                "preview": _as_text(card.get("preview")),
                "weight": weight,
                "tags": list(card.get("tags") or []),
                "card_path": _as_text(card.get("_path")),
            }
        )
    return {"entries": entries}


def apply_global_style_weight(selection: dict[str, Any] | None, weight: float) -> dict[str, Any]:
    """Return a copy of a style selection with the same weight on every entry."""
    if not isinstance(selection, dict):
        return {"entries": []}
    uniform = _as_float(weight, 1.0)
    entries: list[dict[str, Any]] = []
    for item in selection.get("entries") or []:
        if not isinstance(item, dict):
            continue
        copy = dict(item)
        copy["weight"] = uniform
        entries.append(copy)
    return {"entries": entries}


def style_selection_with_weight_override(
    selection: dict[str, Any] | None,
    *,
    override: bool = False,
    weight: float = 1.0,
) -> dict[str, Any]:
    """Apply a global style LoRA weight when override is enabled."""
    base = selection if isinstance(selection, dict) else {"entries": []}
    if not override:
        return base
    return apply_global_style_weight(base, weight)


def apply_style_selection(stack: dict[str, Any], selection: dict[str, Any] | None) -> str:
    """Append resolved style LoRAs to a stack and return leftover trigger text."""
    leftovers: list[str] = []
    if not isinstance(selection, dict):
        return ""
    entries = stack.setdefault("entries", [])
    for item in selection.get("entries") or []:
        if not isinstance(item, dict):
            continue
        name = _as_text(item.get("path") or item.get("lora"))
        if not name:
            continue
        weight = _as_float(item.get("weight"), 1.0)
        trigger = _as_text(item.get("trigger"))
        entries.append(make_lora_entry("style", name, weight, weight, trigger))
        if trigger:
            leftovers.append(trigger)
    return ", ".join(leftovers)


def style_cards_mtime_token(selection: str = "", *, card_type: str = "style") -> float:
    """Return a combined mtime token for style cards used by a selection."""
    total = 0.0
    try:
        chosen = parse_style_selection(selection)
    except ValueError:
        chosen = []
    ids = {item["id"] for item in chosen}
    for relative_path in list_style_card_files(card_type):
        try:
            card = load_style_card(card_type, relative_path)
        except (OSError, ValueError, yaml.YAMLError):
            continue
        if ids and _as_text(card.get("id")) not in ids and relative_path not in ids:
            continue
        try:
            total += resolve_style_card_path(card_type, relative_path).stat().st_mtime
        except OSError:
            continue
    return total


class LoadSubstrateCard:
    """ComfyUI node that loads a YAML substrate card into a dictionary."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "card": (
                    "STRING",
                    {
                        "default": NONE_SUBSTRATE_CHOICE,
                        "multiline": False,
                        "tooltip": "Choose None to skip substrate LoRAs.",
                    },
                ),
            },
        }

    RETURN_TYPES = ("SUBSTRATE_CARD", "STRING")
    RETURN_NAMES = ("card", "substrate")
    FUNCTION = "load"
    CATEGORY = "ArtsyStages/Cards"

    def load(self, card: str) -> tuple[dict[str, Any], str]:
        loaded = load_substrate_card_choice(card)
        return (loaded, substrate_prompt_text(loaded))

    @classmethod
    def IS_CHANGED(cls, card: str) -> float:
        if is_none_substrate_choice(card):
            return 0.0
        try:
            return resolve_style_card_path("substrate", card).stat().st_mtime
        except (OSError, ValueError):
            return 0.0

    @classmethod
    def VALIDATE_INPUTS(cls, card: str) -> bool | str:
        if is_none_substrate_choice(card):
            return True
        try:
            resolve_style_card_path("substrate", card)
        except (OSError, ValueError) as exc:
            return str(exc)
        return True


def _make_select_style_loras_node(
    card_type: str,
    class_name: str,
    display_name: str,
    *,
    global_weight_override: bool = False,
    style_trigger_placement: bool = False,
) -> type:
    """Create a style LoRA selector node for one card library."""

    class SelectStyleLorasNode:
        """Select one or more style LoRA cards and override weights per selection."""

        _card_type = card_type
        _global_weight_override = global_weight_override
        _style_trigger_placement = style_trigger_placement

        @classmethod
        def INPUT_TYPES(cls) -> dict[str, Any]:
            required: dict[str, Any] = {
                "selection": ("STRING", {"default": "[]", "multiline": False}),
            }
            if cls._global_weight_override:
                required["override_style_weight"] = ("BOOLEAN", {"default": False})
                required["style_weight"] = (
                    "FLOAT",
                    {"default": 1.0, "min": 0.0, "max": 2.0, "step": 0.05},
                )
            if cls._style_trigger_placement:
                required["style_trigger_placement"] = (
                    list(STYLE_TRIGGER_PLACEMENTS),
                    {
                        "default": "append style prompt",
                        "tooltip": "Where style LoRA trigger tags are merged in Assemble Character Prompt.",
                    },
                )
            return {"required": required}

        RETURN_TYPES = ("STYLE_SELECTION", "LORA_STACK", "STRING", "STRING")
        RETURN_NAMES = ("selection", "loras", "summary", "style_lora")
        FUNCTION = "select"
        CATEGORY = "ArtsyStages/LoRAs"

        def select(
            self,
            selection: str = "[]",
            override_style_weight: bool = False,
            style_weight: float = 1.0,
            style_trigger_placement: str = "append style prompt",
        ) -> tuple[dict[str, Any], dict[str, Any], str, str]:
            resolved = resolve_style_selection(selection, card_type=self._card_type)
            if self._global_weight_override:
                resolved = style_selection_with_weight_override(
                    resolved,
                    override=override_style_weight,
                    weight=style_weight,
                )
            stack = empty_lora_stack()
            apply_style_selection(stack, resolved)
            if self._style_trigger_placement:
                placement = style_trigger_placement.strip()
                if placement in STYLE_TRIGGER_PLACEMENTS:
                    stack["style_trigger_placement"] = placement
            entries = [item for item in resolved.get("entries") or [] if isinstance(item, dict)]
            summary = "; ".join(f"{item['name']}@{item['weight']}" for item in entries)
            first = entries[0] if entries else {}
            style_lora = _as_text(first.get("id")) or Path(_as_text(first.get("lora") or first.get("path"))).stem
            return (resolved, stack, summary, style_lora or "vanilla")

        @classmethod
        def IS_CHANGED(cls, selection: str = "[]", **_kwargs: Any) -> str:
            return f"{selection}|{style_cards_mtime_token(selection, card_type=card_type)}"

        @classmethod
        def VALIDATE_INPUTS(cls, selection: str = "[]", **_kwargs: Any) -> bool | str:
            try:
                resolve_style_selection(selection, card_type=card_type)
            except (OSError, ValueError, json.JSONDecodeError) as exc:
                return str(exc)
            return True

    SelectStyleLorasNode.__name__ = class_name
    SelectStyleLorasNode.__qualname__ = class_name
    return SelectStyleLorasNode


SelectIllustriousStyleLoras = _make_select_style_loras_node(
    "style",
    "SelectIllustriousStyleLoras",
    "Select Illustrious Style LoRAs",
    global_weight_override=True,
)
SelectKrea2StyleLoras = _make_select_style_loras_node(
    "krea2_style",
    "ArtsyStages_SelectKrea2StyleLoras",
    "Select Krea 2 Style LoRAs",
)
SelectMinimaxH3ImageStyleLoras = _make_select_style_loras_node(
    "minimax_h3_image_style",
    "ArtsyStages_SelectMinimaxH3ImageStyleLoras",
    "Select MiniMax H3 Image Style LoRAs",
    style_trigger_placement=True,
)


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_LoadSubstrateCard": LoadSubstrateCard,
    "ArtsyStages_SelectIllustriousStyleLoras": SelectIllustriousStyleLoras,
    "ArtsyStages_SelectKrea2StyleLoras": SelectKrea2StyleLoras,
    "ArtsyStages_SelectMinimaxH3ImageStyleLoras": SelectMinimaxH3ImageStyleLoras,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_LoadSubstrateCard": "Load Substrate Card",
    "ArtsyStages_SelectIllustriousStyleLoras": "Select Illustrious Style LoRAs",
    "ArtsyStages_SelectKrea2StyleLoras": "Select Krea 2 Style LoRAs",
    "ArtsyStages_SelectMinimaxH3ImageStyleLoras": "Select MiniMax H3 Image Style LoRAs",
}
