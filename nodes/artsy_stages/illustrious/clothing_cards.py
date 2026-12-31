"""Clothing card loading, saving, listing, and the Select Clothing node."""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from typing import Any

import yaml

from .cards import empty_character_card
from ..shared.config import get_card_template_path, get_configured_dir, get_path_setting
from ..shared.favorites import (
    ILLUSTRIOUS_FAVORITES_STORE,
    card_favorites_json_path,
    path_is_favorite,
    resolve_favorites_json_path,
    update_favorite_paths,
)
from ..generic.loras import (
    build_lora_file_index,
    build_lora_lookup,
    format_lora_tag,
    parse_lora_tags,
    resolve_lora_file,
    strip_lora_tags,
)

CARD_EXTENSIONS = {".yaml", ".yml"}
CLOTHING_FAVORITES_FILE = "clothing_card_favorites.json"
_SAFE_SEGMENT = re.compile(r"[^A-Za-z0-9._ -]+")
_SAFE_ID = re.compile(r"[^A-Za-z0-9._-]+")
_EMPTY_LORA_TAG = re.compile(r"^<lora:\s*:?\s*[\d.]*\s*>$", re.IGNORECASE)
# Card authors mark replaceable colors as [purple] or [light blue].
_COLOR_MARKER = re.compile(r"\[([^\[\]]+)\]")

CLOTHING_FIELDS = (
    "upper_body",
    "lower_body",
    "extra_front",
    "extra_rear",
    "footwear",
    "lora",
)

CLOTHING_CARD_TEMPLATE: dict[str, Any] = {
    "id": "",
    "name": "",
    "clothing": {
        "upper_body": "",
        "lower_body": "",
        "extra_front": "",
        "extra_rear": "",
        "footwear": "",
        "lora": "",
    },
    "extra": "",
    "extra_negative": "",
    "tags": [],
    "notes": "",
}


def _as_text(value: Any) -> str:
    """Coerce a YAML scalar to a stripped string."""
    if value is None:
        return ""
    return str(value).strip()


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


def _join_prompt(*parts: str) -> str:
    """Join non-empty prompt fragments with comma separation."""
    cleaned = [part.strip().strip(",") for part in parts if part and part.strip()]
    return ", ".join(cleaned)


def _posix_relative(path: Path, root: Path) -> str:
    """Return a forward-slash path relative to the cards directory."""
    return path.resolve().relative_to(root.resolve()).as_posix()


def empty_clothing_card() -> dict[str, Any]:
    """Return a deep copy of the empty clothing card template."""
    return copy.deepcopy(CLOTHING_CARD_TEMPLATE)


def get_clothing_cards_dir() -> Path:
    """Return the configured clothing cards directory, creating it if needed."""
    return get_configured_dir("clothing_cards")


def get_clothing_cards_path_setting() -> str:
    """Return the configured clothing cards path string."""
    return get_path_setting("clothing_cards")


def normalize_clothing_lora(value: Any) -> str:
    """Keep a usable clothing LoRA tag or filename, dropping empty placeholder tags."""
    text = _as_text(value)
    if not text or _EMPTY_LORA_TAG.match(text):
        return ""
    tags = parse_lora_tags(text)
    leftover = strip_lora_tags(text)
    if tags:
        rebuilt = " ".join(tag["tag"] for tag in tags)
        return f"{rebuilt} {leftover}".strip() if leftover else rebuilt
    if leftover.lower().startswith("<lora:"):
        return ""
    return text


def clothing_lora_from_lora_info(stem: str, weight: float = 1.0) -> str:
    """Build a clothing LoRA tag from an installed LoRA stem."""
    name = _as_text(stem)
    if not name:
        return ""
    return format_lora_tag(name, weight, weight)


def resolve_color_markers(text: str, color: str = "") -> str:
    """Unwrap [color] markers, optionally replacing the marked color."""
    raw = _as_text(text)
    if not raw:
        return ""
    override = _as_text(color)

    def replace(match: re.Match[str]) -> str:
        inner = match.group(1).strip()
        return override or inner

    return _COLOR_MARKER.sub(replace, raw)


def apply_clothing_weight(lora: str, weight: float, *, override_weight: bool = False) -> str:
    """Rewrite clothing LoRA tags when override_weight is enabled."""
    text = _as_text(lora)
    if not text or not override_weight:
        return text
    value = float(weight)
    tags = parse_lora_tags(text)
    leftover = strip_lora_tags(text)
    if tags:
        rebuilt = " ".join(format_lora_tag(tag["name"], value, value) for tag in tags)
        return f"{rebuilt} {leftover}".strip() if leftover else rebuilt
    if leftover:
        return format_lora_tag(leftover, value, value)
    return text


def apply_clothing_overrides(
    clothing_card: dict[str, Any] | None,
    *,
    override_weight: bool = False,
    weight: float = 1.0,
    color_override: str = "",
) -> dict[str, Any]:
    """Copy a clothing card and apply optional LoRA weight and color overrides."""
    card = normalize_clothing_card(
        clothing_card if isinstance(clothing_card, dict) else {},
        fallback_id=_as_text((clothing_card or {}).get("id") if isinstance(clothing_card, dict) else ""),
    )
    clothing = card["clothing"]
    for key in ("upper_body", "lower_body", "extra_front", "extra_rear", "footwear"):
        clothing[key] = resolve_color_markers(clothing.get(key), color_override)
    clothing["lora"] = apply_clothing_weight(
        clothing.get("lora"),
        weight,
        override_weight=override_weight,
    )
    card["extra"] = resolve_color_markers(card.get("extra"), color_override)
    card["extra_negative"] = resolve_color_markers(card.get("extra_negative"), color_override)
    return card


def _mapping(value: Any) -> dict[str, Any]:
    """Return a dict or an empty mapping."""
    return value if isinstance(value, dict) else {}


def normalize_clothing_card(loaded: dict[str, Any] | None, *, fallback_id: str = "") -> dict[str, Any]:
    """Fill defaults and coerce old or new clothing YAML into the current card shape."""
    source = loaded if isinstance(loaded, dict) else {}
    clothing = _mapping(source.get("clothing"))
    override = _mapping(source.get("outfit_override"))
    card = empty_clothing_card()
    card_id = _as_text(source.get("id")) or _as_text(override.get("name")) or fallback_id
    card["id"] = card_id
    card["name"] = _as_text(source.get("name")) or _as_text(override.get("name")) or card_id
    for key in ("upper_body", "lower_body", "extra_front", "extra_rear", "footwear"):
        card["clothing"][key] = _as_text(clothing.get(key))
    card["clothing"]["lora"] = normalize_clothing_lora(
        clothing.get("lora") or override.get("lora") or source.get("lora")
    )
    extra = _as_text(source.get("extra"))
    override_prompt = _as_text(override.get("prompt"))
    if override_prompt and override_prompt.lower() not in extra.lower():
        extra = _join_prompt(extra, override_prompt)
    card["extra"] = extra
    card["extra_negative"] = _as_text(source.get("extra_negative"))
    card["tags"] = _as_str_list(source.get("tags"))
    card["notes"] = _as_text(source.get("notes"))
    return card


def _yaml_scalar(value: Any) -> str:
    """Dump a scalar with stable quoting."""
    if isinstance(value, bool):
        return "true" if value else "false"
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


def dump_clothing_card(card: dict[str, Any]) -> str:
    """Serialize a clothing card in the pack template layout."""
    normalized = normalize_clothing_card(card, fallback_id=_as_text(card.get("id")))
    clothing = normalized["clothing"]
    lines = [
        f"id: {_yaml_scalar(normalized['id'])}",
        f"name: {_yaml_scalar(normalized['name'])}",
        "clothing:",
        f"  upper_body: {_yaml_scalar(clothing['upper_body'])}",
        f"  lower_body: {_yaml_scalar(clothing['lower_body'])}",
        f"  extra_front: {_yaml_scalar(clothing['extra_front'])}",
        f"  extra_rear: {_yaml_scalar(clothing['extra_rear'])}",
        f"  footwear: {_yaml_scalar(clothing['footwear'])}",
        f"  lora: {_yaml_scalar(clothing['lora'])}",
        f"extra: {_yaml_scalar(normalized['extra'])}",
        f"extra_negative: {_yaml_scalar(normalized['extra_negative'])}",
    ]
    lines.extend(_yaml_list("tags", normalized.get("tags") or []))
    lines.append(f"notes: {_yaml_scalar(normalized['notes'])}")
    return "\n".join(lines) + "\n"


def get_template_yaml() -> str:
    """Return the clothing card template YAML text."""
    template_path = get_card_template_path("clothing_card.yaml")
    if template_path.is_file():
        return template_path.read_text(encoding="utf-8")
    return dump_clothing_card(empty_clothing_card())


def list_clothing_card_files() -> list[str]:
    """Return YAML card paths from the configured directory, including subfolders."""
    directory = get_clothing_cards_dir().resolve()
    names = [
        _posix_relative(path, directory)
        for path in directory.rglob("*")
        if path.is_file() and path.suffix.lower() in CARD_EXTENSIONS
    ]
    names.sort(key=str.lower)
    return names


def list_clothing_card_folders() -> list[str]:
    """Return subfolder paths under the clothing cards directory."""
    directory = get_clothing_cards_dir().resolve()
    folders = [
        _posix_relative(path, directory)
        for path in directory.rglob("*")
        if path.is_dir()
    ]
    folders.sort(key=str.lower)
    return folders


def resolve_clothing_card_path(relative_path: str, *, must_exist: bool = True) -> Path:
    """Resolve a card path inside the configured clothing cards directory."""
    raw = (relative_path or "").strip().replace("\\", "/")
    if not raw:
        raise ValueError("Clothing card path is empty.")
    cards_dir = get_clothing_cards_dir().resolve()
    card_path = (cards_dir / raw).resolve()
    if not card_path.is_relative_to(cards_dir):
        raise ValueError(f"Clothing card path escapes the cards directory: {raw}")
    if card_path.suffix.lower() not in CARD_EXTENSIONS:
        raise ValueError("Clothing cards must use a .yaml or .yml extension.")
    if must_exist and not card_path.is_file():
        raise FileNotFoundError(f"Clothing card not found: {card_path}")
    return card_path


def sanitize_clothing_card_relative_path(folder: str, filename: str) -> str:
    """Build a safe relative card path from a folder and filename."""
    raw_name = Path((filename or "").strip()).name
    if not raw_name:
        raise ValueError("Clothing card filename is empty.")
    stem = Path(raw_name).stem.strip()
    suffix = Path(raw_name).suffix.lower() or ".yaml"
    if suffix not in CARD_EXTENSIONS:
        raise ValueError("Clothing cards must use a .yaml or .yml extension.")
    safe_stem = _SAFE_SEGMENT.sub("_", stem).strip(" ._")
    if not safe_stem:
        raise ValueError("Clothing card filename is invalid.")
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
        raise ValueError(f"Clothing card must be a YAML mapping: {card_path}")
    return data


def parse_clothing_card_yaml(yaml_text: str) -> dict[str, Any]:
    """Parse YAML text and require a mapping."""
    try:
        data = yaml.safe_load(yaml_text) if (yaml_text or "").strip() else {}
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid YAML: {exc}") from exc
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise ValueError("Clothing card YAML must be a mapping.")
    return data


def load_clothing_card(filename: str | Path) -> dict[str, Any]:
    """Load a clothing card YAML file and fill missing keys from the template."""
    card_path = resolve_clothing_card_path(str(filename))
    loaded = _read_yaml_mapping(card_path)
    return normalize_clothing_card(loaded, fallback_id=card_path.stem)


def read_clothing_card_text(relative_path: str) -> str:
    """Return the raw YAML text of a clothing card."""
    return resolve_clothing_card_path(relative_path).read_text(encoding="utf-8")


def validate_clothing_card(card: dict[str, Any], *, relative_path: str = "") -> dict[str, Any]:
    """Normalize a clothing card before saving."""
    normalized = normalize_clothing_card(card, fallback_id=Path(relative_path).stem)
    if not normalized["id"]:
        normalized["id"] = Path(relative_path).stem
    if normalized["id"]:
        normalized["id"] = sanitize_card_id(normalized["id"])
    if not normalized["name"]:
        normalized["name"] = normalized["id"]
    return normalized


def save_clothing_card_yaml(
    relative_path: str,
    yaml_text: str,
    *,
    overwrite: bool = False,
) -> str:
    """Validate and write clothing card YAML, preserving the pasted text after validation."""
    parsed = parse_clothing_card_yaml(yaml_text)
    card_path = resolve_clothing_card_path(relative_path, must_exist=False)
    stored_path = (
        _posix_relative(card_path, get_clothing_cards_dir())
        if card_path.exists()
        else relative_path.replace("\\", "/")
    )
    validate_clothing_card(parsed, relative_path=stored_path)
    if card_path.exists() and not overwrite:
        raise FileExistsError(f"Clothing card already exists: {relative_path}")
    card_path.parent.mkdir(parents=True, exist_ok=True)
    text = yaml_text if yaml_text.endswith("\n") else f"{yaml_text}\n"
    card_path.write_text(text, encoding="utf-8")
    return _posix_relative(card_path, get_clothing_cards_dir())


def save_clothing_card(
    relative_path: str,
    card: dict[str, Any],
    *,
    overwrite: bool = False,
) -> str:
    """Write a normalized clothing card YAML file and return its relative path."""
    if not isinstance(card, dict):
        raise ValueError("Clothing card data must be a mapping.")
    card_path = resolve_clothing_card_path(relative_path, must_exist=False)
    stored_path = relative_path.replace("\\", "/")
    normalized = validate_clothing_card(card, relative_path=stored_path)
    if card_path.exists() and not overwrite:
        raise FileExistsError(f"Clothing card already exists: {relative_path}")
    card_path.parent.mkdir(parents=True, exist_ok=True)
    card_path.write_text(dump_clothing_card(normalized), encoding="utf-8")
    return _posix_relative(card_path, get_clothing_cards_dir())


def load_favorite_paths() -> set[str]:
    """Load favorite card paths from disk."""
    path = resolve_favorites_json_path(ILLUSTRIOUS_FAVORITES_STORE, CLOTHING_FAVORITES_FILE)
    if not path.is_file():
        return set()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return set()
    if not isinstance(data, list):
        return set()
    return {str(item).replace("\\", "/") for item in data if str(item).strip()}


def save_favorite_paths(paths: set[str]) -> None:
    """Persist favorite card paths."""
    path = card_favorites_json_path(ILLUSTRIOUS_FAVORITES_STORE, CLOTHING_FAVORITES_FILE)
    path.parent.mkdir(parents=True, exist_ok=True)
    ordered = sorted(paths, key=str.lower)
    path.write_text(json.dumps(ordered, indent=2) + "\n", encoding="utf-8")


def set_clothing_card_favorite(relative_path: str, favorite: bool) -> bool:
    """Mark or unmark a card as favorite. Returns the stored favorite state."""
    card_path = resolve_clothing_card_path(relative_path)
    stored = _posix_relative(card_path, get_clothing_cards_dir())
    favorites = update_favorite_paths(
        load_favorite_paths(),
        stored=stored,
        relative_path=relative_path,
        favorite=favorite,
    )
    save_favorite_paths(favorites)
    return path_is_favorite(stored, favorites)


def delete_clothing_card(relative_path: str) -> str:
    """Delete a clothing card file and drop it from favorites."""
    card_path = resolve_clothing_card_path(relative_path)
    stored = _posix_relative(card_path, get_clothing_cards_dir())
    card_path.unlink()
    favorites = update_favorite_paths(
        load_favorite_paths(),
        stored=stored,
        relative_path=relative_path,
        favorite=False,
    )
    save_favorite_paths(favorites)
    return stored


def clothing_lora_relative_path(
    lora_text: str,
    *,
    lora_index: list[tuple[str, str]] | None = None,
    lora_lookup: dict[str, str] | None = None,
) -> str:
    """Resolve the installed LoRA file path referenced by a clothing LoRA field."""
    text = normalize_clothing_lora(lora_text)
    if not text:
        return ""
    tags = parse_lora_tags(text)
    name = tags[0]["name"] if tags else strip_lora_tags(text)
    if not name or name.lower().startswith("<lora:"):
        return ""
    resolved = resolve_lora_file(name, lora_index, lora_lookup)
    return resolved or ""


def clothing_prompt_preview(card: dict[str, Any] | None) -> str:
    """Return a short clothing summary for picker rows."""
    if not isinstance(card, dict):
        return ""
    clothing = card.get("clothing") if isinstance(card.get("clothing"), dict) else {}
    return _join_prompt(
        _as_text(clothing.get("upper_body")),
        _as_text(clothing.get("lower_body")),
        _as_text(clothing.get("footwear")),
        _as_text(clothing.get("lora")),
    )


def summarize_clothing_card(
    relative_path: str,
    *,
    favorites: set[str] | None = None,
    lora_index: list[tuple[str, str]] | None = None,
    lora_lookup: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Return list metadata for one clothing card, including invalid files."""
    favorite_paths = favorites if favorites is not None else load_favorite_paths()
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
        "favorite": path_is_favorite(relative_path, favorite_paths),
        "error": "",
        "lora": "",
        "lora_path": "",
        "prompt": "",
    }
    try:
        loaded = _read_yaml_mapping(resolve_clothing_card_path(relative_path))
        clothing = _mapping(loaded.get("clothing"))
        override = _mapping(loaded.get("outfit_override"))
        card_path = Path(relative_path)
        summary["id"] = _as_text(loaded.get("id")) or card_path.stem
        summary["name"] = _as_text(loaded.get("name")) or _as_text(override.get("name")) or summary["id"]
        summary["tags"] = _as_str_list(loaded.get("tags"))
        lora_text = normalize_clothing_lora(
            clothing.get("lora") or override.get("lora") or loaded.get("lora")
        )
        summary["lora"] = lora_text
        summary["lora_path"] = clothing_lora_relative_path(
            lora_text,
            lora_index=lora_index,
            lora_lookup=lora_lookup,
        )
        summary["prompt"] = _join_prompt(
            _as_text(clothing.get("upper_body")),
            _as_text(clothing.get("lower_body")),
            _as_text(clothing.get("footwear")),
            lora_text,
        )
    except (OSError, ValueError, yaml.YAMLError) as exc:
        summary["error"] = str(exc)
    return summary


def _build_clothing_catalog(*, include_template: bool) -> dict[str, Any]:
    directory = get_clothing_cards_dir().resolve()
    favorites = load_favorite_paths()
    lora_index = build_lora_file_index()
    lora_lookup = build_lora_lookup(lora_index)
    cards: list[dict[str, Any]] = []
    folders: list[str] = []
    for path in directory.rglob("*"):
        if path.is_dir():
            folders.append(_posix_relative(path, directory))
            continue
        if path.suffix.lower() not in CARD_EXTENSIONS:
            continue
        relative_path = _posix_relative(path, directory)
        cards.append(
            summarize_clothing_card(
                relative_path,
                favorites=favorites,
                lora_index=lora_index,
                lora_lookup=lora_lookup,
            )
        )
    cards.sort(key=lambda item: (not item["favorite"], item["name"].lower(), item["path"].lower()))
    folders.sort(key=str.lower)
    return {
        "configured_path": get_clothing_cards_path_setting(),
        "directory": str(directory),
        "config_file": str(PACK_ROOT / "config.yaml"),
        "template_file": str(get_card_template_path("clothing_card.yaml")),
        "cards": cards,
        "folders": folders,
        "template": empty_clothing_card() if include_template else {},
        "template_yaml": get_template_yaml() if include_template else "",
    }


def list_clothing_cards(*, refresh: bool = False, include_template: bool = True) -> dict[str, Any]:
    """Return picker payload: cards, folders, and path configuration."""
    from ..shared.card_catalog_cache import cached_catalog_list

    return cached_catalog_list(
        "clothing_cards",
        refresh=refresh,
        build=lambda: _build_clothing_catalog(include_template=include_template),
        load_favorites=load_favorite_paths,
        variant=f"tpl={int(include_template)}",
    )


def apply_clothing_card(
    character_card: dict[str, Any] | None,
    clothing_card: dict[str, Any] | None,
    *,
    override_weight: bool = False,
    weight: float = 1.0,
    color_override: str = "",
) -> dict[str, Any]:
    """Copy a character card and replace its clothing with the selected clothing card."""
    result = copy.deepcopy(character_card) if isinstance(character_card, dict) else empty_character_card()
    clothing_source = clothing_card if isinstance(clothing_card, dict) else {}
    normalized = apply_clothing_overrides(
        clothing_source,
        override_weight=override_weight,
        weight=weight,
        color_override=color_override,
    )
    clothing = result.get("clothing") if isinstance(result.get("clothing"), dict) else {}
    replaced = {
        "upper_body": normalized["clothing"]["upper_body"],
        "lower_body": normalized["clothing"]["lower_body"],
        "footwear": normalized["clothing"]["footwear"],
        "extra_front": normalized["clothing"]["extra_front"],
        "extra_rear": normalized["clothing"]["extra_rear"],
        "lora": normalized["clothing"]["lora"],
    }
    # Keep any extra character clothing keys that later conditionals may add.
    for key, value in clothing.items():
        if key not in replaced:
            replaced[key] = copy.deepcopy(value)
    result["clothing"] = replaced
    result["extra"] = _join_prompt(_as_text(result.get("extra")), normalized["extra"])
    result["extra_negative"] = _join_prompt(
        _as_text(result.get("extra_negative")),
        normalized["extra_negative"],
    )
    return result


def card_from_clothing_lora(relative_path: str) -> dict[str, Any]:
    """Build a clothing-card mapping prefilled from an existing LoRA."""
    from ..shared.lora_library import resolve_lora_info

    info = resolve_lora_info(relative_path)
    stem = _as_text(info.get("stem"))
    trigger = _as_text(info.get("trigger"))
    card = empty_clothing_card()
    card["id"] = stem
    card["name"] = _as_text(info.get("name")) or stem
    card["clothing"]["lora"] = clothing_lora_from_lora_info(stem, float(info.get("weight") or 1.0))
    card["extra"] = trigger
    card["notes"] = ""
    return {
        **card,
        "folder": _as_text(info.get("creator")),
        "filename": f"{stem}.yaml" if stem else "new_clothing.yaml",
        "path": _as_text(info.get("path")),
        "preview": _as_text(info.get("preview")),
        "creator": _as_text(info.get("creator")),
    }


class SelectClothing:
    """Pick a clothing card and override the clothing on an incoming character card."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "card": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": False,
                    },
                ),
                "override_weight": (
                    "BOOLEAN",
                    {
                        "default": False,
                        "tooltip": "When enabled, replace the clothing card LoRA weight.",
                    },
                ),
                "weight": (
                    "FLOAT",
                    {
                        "default": 1.0,
                        "min": 0.0,
                        "max": 10.0,
                        "step": 0.05,
                        "tooltip": "Clothing LoRA weight used when override_weight is enabled.",
                    },
                ),
                "color_override": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": False,
                        "tooltip": "Optional color override for [bracketed] clothing colors.",
                    },
                ),
            },
            "optional": {
                "character_card": ("CHARACTER_CARD",),
            },
        }

    RETURN_TYPES = ("CHARACTER_CARD", "CLOTHING_CARD")
    RETURN_NAMES = ("card", "clothing")
    FUNCTION = "select"
    CATEGORY = "ArtsyStages/Cards"

    def select(
        self,
        card: str,
        override_weight: bool = False,
        weight: float = 1.0,
        color_override: str = "",
        character_card: dict[str, Any] | None = None,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        raw = load_clothing_card(card)
        clothing = apply_clothing_overrides(
            raw,
            override_weight=override_weight,
            weight=weight,
            color_override=color_override,
        )
        overridden = apply_clothing_card(
            character_card,
            raw,
            override_weight=override_weight,
            weight=weight,
            color_override=color_override,
        )
        return (overridden, clothing)

    @classmethod
    def IS_CHANGED(
        cls,
        card: str,
        override_weight: bool = False,
        weight: float = 1.0,
        color_override: str = "",
        character_card: dict[str, Any] | None = None,
    ) -> str:
        try:
            mtime = resolve_clothing_card_path(card).stat().st_mtime
        except (OSError, ValueError):
            mtime = 0.0
        return f"{mtime}:{bool(override_weight)}:{float(weight)}:{_as_text(color_override)}"

    @classmethod
    def VALIDATE_INPUTS(
        cls,
        card: str,
        override_weight: bool = False,
        weight: float = 1.0,
        color_override: str = "",
        character_card: dict[str, Any] | None = None,
    ) -> bool | str:
        try:
            resolve_clothing_card_path(card)
        except (OSError, ValueError) as exc:
            return str(exc)
        return True


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_SelectClothing": SelectClothing,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_SelectClothing": "Select Clothing",
}
