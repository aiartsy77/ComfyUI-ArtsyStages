"""Character card loading, saving, listing, and the Load Illustrious Character Card node."""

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
    get_character_card_quick_filter_tags,
    get_configured_dir,
    get_path_setting,
)
from ..shared.lora_library import folder_creator
from .character_franchise_tags import normalize_tag_list
from ..shared.favorites import (
    card_favorites_json_path,
    favorites_store_for_type_key,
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

# Empty defaults matching character_card.yaml.
CHARACTER_CARD_TEMPLATE: dict[str, Any] = {
    "id": "",
    "name": "",
    "lora": "",
    "trigger": "",
    "prefix": "",
    "tags": [],
    "traits": {
        "eyes": "",
        "hair": "",
        "skin": "",
    },
    "body": {
        "description": "",
        "front": "",
        "rear": "",
    },
    "clothing": {
        "upper_body": "",
        "lower_body": "",
        "footwear": "",
        "extra_front": "",
        "extra_rear": "",
        "lora": "",
    },
    "accessories": "",
    "extra": "",
    "extra_negative": "",
    "locations": {
        "default_lora": "",
        "list": [""],
    },
}

CARD_EXTENSIONS = {".yaml", ".yml"}
DEFAULT_CHARACTER_PROFILE = "illustrious"
CHARACTER_PROFILES: dict[str, dict[str, str]] = {
    "illustrious": {
        "path_key": "character_cards",
        "favorites_file": "character_card_favorites.json",
        "catalog_key": "character_cards",
        "configured_path_hint": "/data/cards/illustrious/characters",
    },
    "krea2": {
        "path_key": "krea2_character_cards",
        "favorites_file": "krea2_character_card_favorites.json",
        "catalog_key": "krea2_character_cards",
        "configured_path_hint": "/data/cards/krea2/characters",
        "template_file": "templates/krea2/character_card.yaml",
    },
    "minimax_h3_image": {
        "path_key": "minimax_h3_image_character_cards",
        "favorites_file": "minimax_h3_image_character_card_favorites.json",
        "catalog_key": "minimax_h3_image_character_cards",
        "configured_path_hint": "/data/cards/minimax_h3_image/characters",
        "template_file": "templates/minimax_h3_image/character_card.yaml",
    },
}
_SAFE_SEGMENT = re.compile(r"[^A-Za-z0-9._ -]+")


def character_profile_info(profile: str) -> dict[str, str]:
    """Return path and catalog metadata for a character card library."""
    key = (profile or DEFAULT_CHARACTER_PROFILE).strip()
    if key == "minimax_h3":
        key = "minimax_h3_image"
    if key not in CHARACTER_PROFILES:
        raise ValueError(f"Unknown character profile: {profile}")
    return CHARACTER_PROFILES[key]


def get_character_cards_dir(profile: str = DEFAULT_CHARACTER_PROFILE) -> Path:
    """Return the configured character card directory for a profile."""
    info = character_profile_info(profile)
    return get_configured_dir(info["path_key"])


def get_character_cards_path_setting(profile: str = DEFAULT_CHARACTER_PROFILE) -> str:
    """Return the configured character cards path string for a profile."""
    info = character_profile_info(profile)
    return get_path_setting(info["path_key"])


def favorites_path(profile: str = DEFAULT_CHARACTER_PROFILE) -> Path:
    """Return the favorites JSON path for a character card library."""
    info = character_profile_info(profile)
    store = favorites_store_for_type_key(profile)
    return resolve_favorites_json_path(store, info["favorites_file"])


def empty_character_card() -> dict[str, Any]:
    """Return a deep copy of the empty character card template."""
    return copy.deepcopy(CHARACTER_CARD_TEMPLATE)


def _posix_relative(path: Path, root: Path) -> str:
    """Return a forward-slash path relative to the cards directory."""
    return path.resolve().relative_to(root.resolve()).as_posix()


def list_character_card_files(profile: str = DEFAULT_CHARACTER_PROFILE) -> list[str]:
    """Return YAML card paths from the configured directory, including subfolders."""
    directory = get_character_cards_dir(profile).resolve()
    names = [
        _posix_relative(path, directory)
        for path in directory.rglob("*")
        if path.is_file() and path.suffix.lower() in CARD_EXTENSIONS
    ]
    names.sort(key=str.lower)
    return names


def list_character_card_folders(profile: str = DEFAULT_CHARACTER_PROFILE) -> list[str]:
    """Return subfolder paths under the character cards directory."""
    directory = get_character_cards_dir(profile).resolve()
    folders = [
        _posix_relative(path, directory)
        for path in directory.rglob("*")
        if path.is_dir()
    ]
    folders.sort(key=str.lower)
    return folders


def resolve_card_path(
    relative_path: str,
    *,
    profile: str = DEFAULT_CHARACTER_PROFILE,
    must_exist: bool = True,
) -> Path:
    """Resolve a card path inside the configured character cards directory."""
    raw = (relative_path or "").strip().replace("\\", "/")
    if not raw:
        raise ValueError("Character card path is empty.")
    cards_dir = get_character_cards_dir(profile).resolve()
    card_path = (cards_dir / raw).resolve()
    if not card_path.is_relative_to(cards_dir):
        raise ValueError(f"Character card path escapes the cards directory: {raw}")
    if card_path.suffix.lower() not in CARD_EXTENSIONS:
        raise ValueError("Character cards must use a .yaml or .yml extension.")
    if must_exist and not card_path.is_file():
        raise FileNotFoundError(f"Character card not found: {card_path}")
    return card_path


def sanitize_card_relative_path(folder: str, filename: str) -> str:
    """Build a safe relative card path from a folder and filename."""
    raw_name = Path((filename or "").strip()).name
    if not raw_name:
        raise ValueError("Character card filename is empty.")
    stem = Path(raw_name).stem.strip()
    suffix = Path(raw_name).suffix.lower() or ".yaml"
    if suffix not in CARD_EXTENSIONS:
        raise ValueError("Character cards must use a .yaml or .yml extension.")
    safe_stem = _SAFE_SEGMENT.sub("_", stem).strip(" ._")
    if not safe_stem:
        raise ValueError("Character card filename is invalid.")
    parts: list[str] = []
    for segment in (folder or "").replace("\\", "/").split("/"):
        cleaned = _SAFE_SEGMENT.sub("_", segment.strip()).strip(" ._")
        if cleaned in {"", ".", ".."}:
            continue
        parts.append(cleaned)
    parts.append(f"{safe_stem}{suffix}")
    return "/".join(parts)


def _apply_defaults(defaults: Any, loaded: Any) -> Any:
    """Fill missing keys from defaults; coerce scalars to the template types."""
    if isinstance(defaults, dict):
        result = copy.deepcopy(defaults)
        if not isinstance(loaded, dict):
            return result
        for key, value in loaded.items():
            if key in result:
                result[key] = _apply_defaults(result[key], value)
            else:
                result[key] = copy.deepcopy(value)
        return result
    if isinstance(defaults, list):
        if not isinstance(loaded, list):
            return copy.deepcopy(defaults)
        # Template lists hold strings; keep the loaded list and coerce items.
        coerced: list[Any] = []
        for item in loaded:
            if item is None:
                coerced.append("")
            elif isinstance(item, (str, int, float, bool)):
                coerced.append(str(item))
            else:
                coerced.append(item)
        return coerced
    if isinstance(defaults, str):
        if loaded is None:
            return ""
        if isinstance(loaded, (str, int, float, bool)):
            return str(loaded)
        return ""
    if loaded is None:
        return copy.deepcopy(defaults)
    return copy.deepcopy(loaded)


def _read_yaml_mapping(card_path: Path) -> dict[str, Any]:
    """Read a YAML mapping from disk, treating empty files as empty cards."""
    with card_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValueError(f"Character card must be a YAML mapping: {card_path}")
    return data


def load_character_card(
    filename: str | Path,
    *,
    profile: str = DEFAULT_CHARACTER_PROFILE,
) -> dict[str, Any]:
    """Load a character card YAML file and fill missing keys from the template."""
    card_path = resolve_card_path(str(filename), profile=profile)
    return _apply_defaults(CHARACTER_CARD_TEMPLATE, _read_yaml_mapping(card_path))


def apply_character_weight(lora: Any, weight: float, *, override_weight: bool = False) -> str:
    """Rewrite character LoRA tags when override_weight is enabled."""
    text = "" if lora is None else str(lora).strip()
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


def apply_character_overrides(
    character_card: dict[str, Any] | None,
    *,
    override_weight: bool = False,
    weight: float = 1.0,
) -> dict[str, Any]:
    """Copy a character card and apply an optional LoRA weight override."""
    card = copy.deepcopy(character_card) if isinstance(character_card, dict) else empty_character_card()
    card["lora"] = apply_character_weight(
        card.get("lora"),
        weight,
        override_weight=override_weight,
    )
    return card


def get_template_yaml(profile: str = DEFAULT_CHARACTER_PROFILE) -> str:
    """Return the character card template YAML text."""
    template_rel = character_profile_info(profile).get("template_file") or ""
    if template_rel:
        profile_template = PACK_ROOT / template_rel
        if profile_template.is_file():
            return profile_template.read_text(encoding="utf-8")
    template_path = get_card_template_path("character_card.yaml")
    if template_path.is_file():
        return template_path.read_text(encoding="utf-8")
    return yaml.safe_dump(
        empty_character_card(),
        default_flow_style=False,
        allow_unicode=True,
        sort_keys=False,
    )


def read_character_card_text(relative_path: str, *, profile: str = DEFAULT_CHARACTER_PROFILE) -> str:
    """Return the raw YAML text of a character card."""
    return resolve_card_path(relative_path, profile=profile).read_text(encoding="utf-8")


def parse_character_card_yaml(yaml_text: str) -> dict[str, Any]:
    """Parse YAML text and require a mapping."""
    try:
        data = yaml.safe_load(yaml_text) if (yaml_text or "").strip() else {}
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid YAML: {exc}") from exc
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise ValueError("Character card YAML must be a mapping.")
    return data


def save_character_card_yaml(
    relative_path: str,
    yaml_text: str,
    *,
    profile: str = DEFAULT_CHARACTER_PROFILE,
    overwrite: bool = False,
) -> str:
    """Validate and write raw character card YAML, preserving the pasted text."""
    parse_character_card_yaml(yaml_text)
    card_path = resolve_card_path(relative_path, profile=profile, must_exist=False)
    if card_path.exists() and not overwrite:
        raise FileExistsError(f"Character card already exists: {relative_path}")
    card_path.parent.mkdir(parents=True, exist_ok=True)
    text = yaml_text if yaml_text.endswith("\n") else f"{yaml_text}\n"
    card_path.write_text(text, encoding="utf-8")
    return _posix_relative(card_path, get_character_cards_dir(profile))


def save_character_card(
    relative_path: str,
    card: dict[str, Any],
    *,
    profile: str = DEFAULT_CHARACTER_PROFILE,
    overwrite: bool = False,
) -> str:
    """Write a character card YAML file and return its relative path."""
    if not isinstance(card, dict):
        raise ValueError("Character card data must be a mapping.")
    card_path = resolve_card_path(relative_path, profile=profile, must_exist=False)
    if card_path.exists() and not overwrite:
        raise FileExistsError(f"Character card already exists: {relative_path}")
    merged = _apply_defaults(CHARACTER_CARD_TEMPLATE, card)
    card_path.parent.mkdir(parents=True, exist_ok=True)
    with card_path.open("w", encoding="utf-8") as handle:
        yaml.safe_dump(
            merged,
            handle,
            default_flow_style=False,
            allow_unicode=True,
            sort_keys=False,
        )
    return _posix_relative(card_path, get_character_cards_dir(profile))


def load_favorite_paths(profile: str = DEFAULT_CHARACTER_PROFILE) -> set[str]:
    """Load favorite card paths from disk."""
    fav_path = favorites_path(profile)
    if not fav_path.is_file():
        return set()
    try:
        data = json.loads(fav_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return set()
    if not isinstance(data, list):
        return set()
    return {str(item).replace("\\", "/") for item in data if str(item).strip()}


def save_favorite_paths(paths: set[str], *, profile: str = DEFAULT_CHARACTER_PROFILE) -> None:
    """Persist favorite card paths."""
    info = character_profile_info(profile)
    store = favorites_store_for_type_key(profile)
    fav_path = card_favorites_json_path(store, info["favorites_file"])
    fav_path.parent.mkdir(parents=True, exist_ok=True)
    ordered = sorted(paths, key=str.lower)
    fav_path.write_text(json.dumps(ordered, indent=2) + "\n", encoding="utf-8")


def set_card_favorite(
    relative_path: str,
    favorite: bool,
    *,
    profile: str = DEFAULT_CHARACTER_PROFILE,
) -> bool:
    """Mark or unmark a card as favorite. Returns the stored favorite state."""
    card_path = resolve_card_path(relative_path, profile=profile)
    stored = _posix_relative(card_path, get_character_cards_dir(profile))
    favorites = update_favorite_paths(
        load_favorite_paths(profile),
        stored=stored,
        relative_path=relative_path,
        favorite=favorite,
    )
    save_favorite_paths(favorites, profile=profile)
    return path_is_favorite(stored, favorites)


def character_lora_relative_path(
    lora_text: str,
    *,
    lora_index: list[tuple[str, str]] | None = None,
    lora_lookup: dict[str, str] | None = None,
) -> str:
    """Resolve the installed LoRA file path referenced by a character card LoRA field."""
    text = "" if lora_text is None else str(lora_text).strip()
    if not text:
        return ""
    tags = parse_lora_tags(text)
    name = tags[0]["name"] if tags else strip_lora_tags(text)
    if not name or name.lower().startswith("<lora:"):
        return ""
    resolved = resolve_lora_file(name, lora_index, lora_lookup)
    return resolved or ""


def delete_character_card(relative_path: str, *, profile: str = DEFAULT_CHARACTER_PROFILE) -> str:
    """Delete a character card file and drop it from favorites."""
    card_path = resolve_card_path(relative_path, profile=profile)
    stored = _posix_relative(card_path, get_character_cards_dir(profile))
    card_path.unlink()
    favorites = update_favorite_paths(
        load_favorite_paths(profile),
        stored=stored,
        relative_path=relative_path,
        favorite=False,
    )
    save_favorite_paths(favorites, profile=profile)
    return stored


def summarize_character_card(
    relative_path: str,
    *,
    profile: str = DEFAULT_CHARACTER_PROFILE,
    favorites: set[str] | None = None,
    lora_index: list[tuple[str, str]] | None = None,
    lora_lookup: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Return list metadata for one card, including invalid files."""
    favorite_paths = favorites if favorites is not None else load_favorite_paths(profile)
    folder = str(Path(relative_path).parent.as_posix())
    if folder == ".":
        folder = ""
    summary: dict[str, Any] = {
        "path": relative_path,
        "filename": Path(relative_path).name,
        "folder": folder,
        "id": "",
        "name": Path(relative_path).stem,
        "favorite": path_is_favorite(relative_path, favorite_paths),
        "error": "",
        "lora": "",
        "lora_path": "",
        "lora_author": "",
        "trigger": "",
        "tags": [],
    }
    try:
        card = load_character_card(relative_path, profile=profile)
        summary["id"] = str(card.get("id") or "")
        summary["name"] = str(card.get("name") or summary["name"])
        lora_text = str(card.get("lora") or "")
        summary["lora"] = lora_text
        summary["lora_path"] = character_lora_relative_path(
            lora_text,
            lora_index=lora_index,
            lora_lookup=lora_lookup,
        )
        summary["lora_author"] = folder_creator(summary["lora_path"]) if summary["lora_path"] else ""
        summary["trigger"] = str(card.get("trigger") or "")
        summary["tags"] = normalize_tag_list(card.get("tags"))
    except (OSError, ValueError, yaml.YAMLError) as exc:
        summary["error"] = str(exc)
    return summary


def _build_character_catalog(*, profile: str, include_template: bool) -> dict[str, Any]:
    favorites = load_favorite_paths(profile)
    lora_index = build_lora_file_index()
    lora_lookup = build_lora_lookup(lora_index)
    cards = [
        summarize_character_card(
            path,
            profile=profile,
            favorites=favorites,
            lora_index=lora_index,
            lora_lookup=lora_lookup,
        )
        for path in list_character_card_files(profile)
    ]
    cards.sort(key=lambda item: (item["name"].lower(), item["path"].lower()))
    payload: dict[str, Any] = {
        "configured_path": get_character_cards_path_setting(profile),
        "directory": str(get_character_cards_dir(profile)),
        "config_file": str(PACK_ROOT / "config.yaml"),
        "template_file": str(
            PACK_ROOT / character_profile_info(profile)["template_file"]
            if character_profile_info(profile).get("template_file")
            else get_card_template_path("character_card.yaml")
        ),
        "cards": cards,
        "folders": list_character_card_folders(profile),
        "template": empty_character_card() if include_template else {},
        "template_yaml": get_template_yaml(profile) if include_template else "",
    }
    if profile == DEFAULT_CHARACTER_PROFILE:
        payload["quick_filter_tags"] = get_character_card_quick_filter_tags()
    return payload


def list_character_cards(
    *,
    profile: str = DEFAULT_CHARACTER_PROFILE,
    refresh: bool = False,
    include_template: bool = True,
) -> dict[str, Any]:
    """Return picker payload: cards, folders, and path configuration."""
    from ..shared.card_catalog_cache import cached_catalog_list

    info = character_profile_info(profile)
    return cached_catalog_list(
        info["catalog_key"],
        refresh=refresh,
        build=lambda: _build_character_catalog(profile=profile, include_template=include_template),
        load_favorites=lambda: load_favorite_paths(profile),
        variant=f"tpl={int(include_template)}",
    )


class LoadCharacterCard:
    """ComfyUI node that loads a YAML character card into a dictionary."""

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
                        "tooltip": "When enabled, replace the character card LoRA weight.",
                    },
                ),
                "weight": (
                    "FLOAT",
                    {
                        "default": 1.0,
                        "min": 0.0,
                        "max": 10.0,
                        "step": 0.05,
                        "tooltip": "Character LoRA weight used when override_weight is enabled.",
                    },
                ),
            },
        }

    RETURN_TYPES = ("CHARACTER_CARD",)
    RETURN_NAMES = ("card",)
    FUNCTION = "load"
    CATEGORY = "ArtsyStages/Cards"

    def load(
        self,
        card: str,
        override_weight: bool = False,
        weight: float = 1.0,
    ) -> tuple[dict[str, Any]]:
        loaded = apply_character_overrides(
            load_character_card(card),
            override_weight=override_weight,
            weight=weight,
        )
        return (loaded,)

    @classmethod
    def IS_CHANGED(
        cls,
        card: str,
        override_weight: bool = False,
        weight: float = 1.0,
    ) -> str:
        try:
            mtime = resolve_card_path(card).stat().st_mtime
        except (OSError, ValueError):
            mtime = 0.0
        return f"{mtime}:{bool(override_weight)}:{float(weight)}"

    @classmethod
    def VALIDATE_INPUTS(
        cls,
        card: str,
        override_weight: bool = False,
        weight: float = 1.0,
    ) -> bool | str:
        try:
            resolve_card_path(card)
        except (OSError, ValueError) as exc:
            return str(exc)
        return True


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_LoadCharacterCard": LoadCharacterCard,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_LoadCharacterCard": "Load Illustrious Character Card",
}
