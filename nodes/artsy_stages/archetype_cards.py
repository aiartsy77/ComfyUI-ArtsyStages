"""Archetype card loading, saving, listing, and merge onto character cards."""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from typing import Any

import yaml

from .cards import (
    CHARACTER_CARD_TEMPLATE,
    _apply_defaults,
    empty_character_card,
)
from .config import PACK_ROOT, get_archetype_cards_dir, get_archetype_cards_path_setting
from .favorites import path_is_favorite, update_favorite_paths

CARD_EXTENSIONS = {".yaml", ".yml"}
FAVORITES_PATH = PACK_ROOT / "data" / "archetype_card_favorites.json"
_SAFE_SEGMENT = re.compile(r"[^A-Za-z0-9._ -]+")
_IDENTITY_KEYS = frozenset({"id", "name", "lora", "trigger", "prefix"})

ARCHETYPE_CARD_TEMPLATE: dict[str, Any] = {
    key: copy.deepcopy(value)
    for key, value in CHARACTER_CARD_TEMPLATE.items()
    if key not in _IDENTITY_KEYS
}


def _as_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _mapping(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _join_prompt(*parts: str) -> str:
    cleaned = [part.strip().strip(",") for part in parts if part and part.strip()]
    return ", ".join(cleaned)


def empty_archetype_card() -> dict[str, Any]:
    """Return a deep copy of the empty archetype card template."""
    return copy.deepcopy(ARCHETYPE_CARD_TEMPLATE)


def _posix_relative(path: Path, root: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()


def get_template_yaml() -> str:
    template_path = PACK_ROOT / "archetype_card.yaml"
    if template_path.is_file():
        return template_path.read_text(encoding="utf-8")
    return yaml.safe_dump(
        empty_archetype_card(),
        default_flow_style=False,
        allow_unicode=True,
        sort_keys=False,
    )


def list_archetype_card_files() -> list[str]:
    directory = get_archetype_cards_dir().resolve()
    names = [
        _posix_relative(path, directory)
        for path in directory.rglob("*")
        if path.is_file() and path.suffix.lower() in CARD_EXTENSIONS
    ]
    names.sort(key=str.lower)
    return names


def list_archetype_card_folders() -> list[str]:
    directory = get_archetype_cards_dir().resolve()
    folders = [
        _posix_relative(path, directory)
        for path in directory.rglob("*")
        if path.is_dir()
    ]
    folders.sort(key=str.lower)
    return folders


def resolve_archetype_card_path(relative_path: str, *, must_exist: bool = True) -> Path:
    raw = (relative_path or "").strip().replace("\\", "/")
    if not raw:
        raise ValueError("Archetype card path is empty.")
    cards_dir = get_archetype_cards_dir().resolve()
    card_path = (cards_dir / raw).resolve()
    if not card_path.is_relative_to(cards_dir):
        raise ValueError(f"Archetype card path escapes the cards directory: {raw}")
    if card_path.suffix.lower() not in CARD_EXTENSIONS:
        raise ValueError("Archetype cards must use a .yaml or .yml extension.")
    if must_exist and not card_path.is_file():
        raise FileNotFoundError(f"Archetype card not found: {card_path}")
    return card_path


def sanitize_archetype_card_relative_path(folder: str, filename: str) -> str:
    raw_name = Path((filename or "").strip()).name
    if not raw_name:
        raise ValueError("Archetype card filename is empty.")
    stem = Path(raw_name).stem.strip()
    suffix = Path(raw_name).suffix.lower() or ".yaml"
    if suffix not in CARD_EXTENSIONS:
        raise ValueError("Archetype cards must use a .yaml or .yml extension.")
    safe_stem = _SAFE_SEGMENT.sub("_", stem).strip(" ._")
    if not safe_stem:
        raise ValueError("Archetype card filename is invalid.")
    parts: list[str] = []
    for segment in (folder or "").replace("\\", "/").split("/"):
        cleaned = _SAFE_SEGMENT.sub("_", segment.strip()).strip(" ._")
        if cleaned in {"", ".", ".."}:
            continue
        parts.append(cleaned)
    parts.append(f"{safe_stem}{suffix}")
    return "/".join(parts)


def _read_yaml_mapping(card_path: Path) -> dict[str, Any]:
    with card_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValueError(f"Archetype card must be a YAML mapping: {card_path}")
    return data


def split_eyes_and_skin(eyes_value: Any) -> tuple[str, str]:
    parts = [part.strip() for part in _as_text(eyes_value).split(",") if part.strip()]
    eyes = [part for part in parts if part.lower().endswith("eyes")]
    skin = [part for part in parts if not part.lower().endswith("eyes")]
    return ", ".join(eyes), ", ".join(skin)


def migrate_locations(value: Any) -> dict[str, Any]:
    items: list[str] = []
    if isinstance(value, list):
        items = [_as_text(item) for item in value if _as_text(item)]
    elif isinstance(value, dict):
        raw_list = value.get("list", [])
        if isinstance(raw_list, list):
            items = [_as_text(item) for item in raw_list if _as_text(item)]
        return {
            "default_lora": _as_text(value.get("default_lora")),
            "list": items or [""],
        }
    elif _as_text(value):
        items = [_as_text(value)]
    return {
        "default_lora": "",
        "list": items or [""],
    }


def normalize_legacy_archetype(loaded: dict[str, Any]) -> dict[str, Any]:
    """Map old PeerNodes archetype YAML onto the current archetype card shape."""
    card = empty_archetype_card()
    traits = _mapping(loaded.get("traits"))
    clothing = _mapping(loaded.get("clothing"))
    outfit_override = _mapping(loaded.get("outfit_override"))
    specs = _mapping(loaded.get("specs"))
    body = _mapping(loaded.get("body"))
    eyes, skin = split_eyes_and_skin(traits.get("eyes"))
    card["traits"]["eyes"] = eyes or _as_text(traits.get("eyes"))
    card["traits"]["hair"] = _as_text(traits.get("hair"))
    card["traits"]["skin"] = skin or _as_text(traits.get("skin"))
    card["body"]["description"] = _as_text(body.get("description"))
    card["body"]["front"] = _as_text(body.get("front") or specs.get("breasts"))
    card["body"]["rear"] = _as_text(body.get("rear"))
    card["clothing"]["upper_body"] = _as_text(clothing.get("upper_body"))
    card["clothing"]["lower_body"] = _as_text(clothing.get("lower_body"))
    card["clothing"]["footwear"] = _as_text(clothing.get("footwear"))
    card["clothing"]["extra_front"] = _as_text(clothing.get("extra_front"))
    card["clothing"]["extra_rear"] = _as_text(clothing.get("extra_rear"))
    card["clothing"]["lora"] = _as_text(clothing.get("lora") or outfit_override.get("lora"))
    extra = _as_text(loaded.get("extra"))
    outfit_prompt = _as_text(outfit_override.get("prompt"))
    if outfit_prompt and outfit_prompt.lower() not in extra.lower():
        extra = _join_prompt(extra, outfit_prompt)
    card["accessories"] = _as_text(loaded.get("accessories"))
    card["extra"] = extra
    card["extra_negative"] = _as_text(loaded.get("extra_negative"))
    card["locations"] = migrate_locations(loaded.get("locations"))
    return _apply_defaults(ARCHETYPE_CARD_TEMPLATE, card)


def load_archetype_card(filename: str | Path) -> dict[str, Any]:
    """Load an archetype card YAML file and fill missing keys from the template."""
    card_path = resolve_archetype_card_path(str(filename))
    loaded = _read_yaml_mapping(card_path)
    if any(key in loaded for key in ("specs", "outfit_override")):
        return normalize_legacy_archetype(loaded)
    stripped = {key: value for key, value in loaded.items() if key not in _IDENTITY_KEYS}
    return _apply_defaults(ARCHETYPE_CARD_TEMPLATE, stripped)


def read_archetype_card_text(relative_path: str) -> str:
    return resolve_archetype_card_path(relative_path).read_text(encoding="utf-8")


def parse_archetype_card_yaml(yaml_text: str) -> dict[str, Any]:
    try:
        data = yaml.safe_load(yaml_text) if (yaml_text or "").strip() else {}
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid YAML: {exc}") from exc
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise ValueError("Archetype card YAML must be a mapping.")
    return data


def save_archetype_card_yaml(
    relative_path: str,
    yaml_text: str,
    *,
    overwrite: bool = False,
) -> str:
    parse_archetype_card_yaml(yaml_text)
    card_path = resolve_archetype_card_path(relative_path, must_exist=False)
    if card_path.exists() and not overwrite:
        raise FileExistsError(f"Archetype card already exists: {relative_path}")
    card_path.parent.mkdir(parents=True, exist_ok=True)
    text = yaml_text if yaml_text.endswith("\n") else f"{yaml_text}\n"
    card_path.write_text(text, encoding="utf-8")
    return _posix_relative(card_path, get_archetype_cards_dir())


def save_archetype_card(
    relative_path: str,
    card: dict[str, Any],
    *,
    overwrite: bool = False,
) -> str:
    if not isinstance(card, dict):
        raise ValueError("Archetype card data must be a mapping.")
    card_path = resolve_archetype_card_path(relative_path, must_exist=False)
    if card_path.exists() and not overwrite:
        raise FileExistsError(f"Archetype card already exists: {relative_path}")
    stripped = {key: value for key, value in card.items() if key not in _IDENTITY_KEYS}
    merged = _apply_defaults(ARCHETYPE_CARD_TEMPLATE, stripped)
    card_path.parent.mkdir(parents=True, exist_ok=True)
    with card_path.open("w", encoding="utf-8") as handle:
        yaml.safe_dump(
            merged,
            handle,
            default_flow_style=False,
            allow_unicode=True,
            sort_keys=False,
        )
    return _posix_relative(card_path, get_archetype_cards_dir())


def load_favorite_paths() -> set[str]:
    if not FAVORITES_PATH.is_file():
        return set()
    try:
        data = json.loads(FAVORITES_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return set()
    if not isinstance(data, list):
        return set()
    return {str(item).replace("\\", "/") for item in data if str(item).strip()}


def save_favorite_paths(paths: set[str]) -> None:
    FAVORITES_PATH.parent.mkdir(parents=True, exist_ok=True)
    ordered = sorted(paths, key=str.lower)
    FAVORITES_PATH.write_text(json.dumps(ordered, indent=2) + "\n", encoding="utf-8")


def set_archetype_card_favorite(relative_path: str, favorite: bool) -> bool:
    card_path = resolve_archetype_card_path(relative_path)
    stored = _posix_relative(card_path, get_archetype_cards_dir())
    favorites = update_favorite_paths(
        load_favorite_paths(),
        stored=stored,
        relative_path=relative_path,
        favorite=favorite,
    )
    save_favorite_paths(favorites)
    return path_is_favorite(stored, favorites)


def delete_archetype_card(relative_path: str) -> str:
    card_path = resolve_archetype_card_path(relative_path)
    stored = _posix_relative(card_path, get_archetype_cards_dir())
    card_path.unlink()
    favorites = update_favorite_paths(
        load_favorite_paths(),
        stored=stored,
        relative_path=relative_path,
        favorite=False,
    )
    save_favorite_paths(favorites)
    return stored


def summarize_archetype_card(relative_path: str) -> dict[str, Any]:
    favorites = load_favorite_paths()
    folder = str(Path(relative_path).parent.as_posix())
    if folder == ".":
        folder = ""
    summary: dict[str, Any] = {
        "path": relative_path,
        "filename": Path(relative_path).name,
        "folder": folder,
        "name": Path(relative_path).stem,
        "favorite": path_is_favorite(relative_path, favorites),
        "error": "",
        "preview": "",
    }
    try:
        card = load_archetype_card(relative_path)
        clothing = _mapping(card.get("clothing"))
        summary["preview"] = _join_prompt(
            _as_text(_mapping(card.get("traits")).get("hair")),
            _as_text(clothing.get("upper_body")),
        )
    except (OSError, ValueError, yaml.YAMLError) as exc:
        summary["error"] = str(exc)
    return summary


def _build_archetype_catalog(*, include_template: bool) -> dict[str, Any]:
    cards = [summarize_archetype_card(path) for path in list_archetype_card_files()]
    cards.sort(key=lambda item: (not item["favorite"], item["name"].lower(), item["path"].lower()))
    return {
        "configured_path": get_archetype_cards_path_setting(),
        "directory": str(get_archetype_cards_dir()),
        "config_file": str(PACK_ROOT / "config.yaml"),
        "template_file": str(PACK_ROOT / "archetype_card.yaml"),
        "cards": cards,
        "folders": list_archetype_card_folders(),
        "template": empty_archetype_card() if include_template else {},
        "template_yaml": get_template_yaml() if include_template else "",
    }


def list_archetype_cards(*, refresh: bool = False, include_template: bool = True) -> dict[str, Any]:
    from .card_catalog_cache import cached_catalog_list

    return cached_catalog_list(
        "archetype_cards",
        refresh=refresh,
        build=lambda: _build_archetype_catalog(include_template=include_template),
        load_favorites=load_favorite_paths,
        variant=f"tpl={int(include_template)}",
    )


def _deep_merge_archetype(base: dict[str, Any], update: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(base)
    for key, value in update.items():
        if key in _IDENTITY_KEYS:
            continue
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge_archetype(result[key], value)
        else:
            result[key] = copy.deepcopy(value)
    return result


def apply_archetype_card(
    character_card: dict[str, Any] | None,
    archetype_card: dict[str, Any] | None,
) -> dict[str, Any]:
    """Merge an archetype onto a character card, preserving identity and character LoRA fields."""
    base = copy.deepcopy(character_card) if isinstance(character_card, dict) else empty_character_card()
    update = _apply_defaults(
        ARCHETYPE_CARD_TEMPLATE,
        {key: value for key, value in (archetype_card or {}).items() if key not in _IDENTITY_KEYS}
        if isinstance(archetype_card, dict)
        else {},
    )
    return _deep_merge_archetype(base, update)


class LoadArchetypeCard:
    """Load a YAML archetype card (appearance template without character LoRA identity)."""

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
            },
        }

    RETURN_TYPES = ("ARCHETYPE_CARD",)
    RETURN_NAMES = ("card",)
    FUNCTION = "load"
    CATEGORY = "ArtsyStages/Cards"

    def load(self, card: str) -> tuple[dict[str, Any]]:
        return (load_archetype_card(card),)

    @classmethod
    def IS_CHANGED(cls, card: str) -> str:
        try:
            mtime = resolve_archetype_card_path(card).stat().st_mtime
        except (OSError, ValueError):
            mtime = 0.0
        return str(mtime)

    @classmethod
    def VALIDATE_INPUTS(cls, card: str) -> bool | str:
        try:
            resolve_archetype_card_path(card)
        except (OSError, ValueError) as exc:
            return str(exc)
        return True


class ApplyArchetype:
    """Merge an archetype card onto a character card."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "character_card": ("CHARACTER_CARD",),
                "archetype_card": ("ARCHETYPE_CARD",),
            },
        }

    RETURN_TYPES = ("CHARACTER_CARD",)
    RETURN_NAMES = ("card",)
    FUNCTION = "apply"
    CATEGORY = "ArtsyStages/Cards"

    def apply(
        self,
        character_card: dict[str, Any],
        archetype_card: dict[str, Any],
    ) -> tuple[dict[str, Any]]:
        return (apply_archetype_card(character_card, archetype_card),)


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_LoadArchetypeCard": LoadArchetypeCard,
    "ArtsyStages_ApplyArchetype": ApplyArchetype,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_LoadArchetypeCard": "Load Archetype Card",
    "ArtsyStages_ApplyArchetype": "Apply Archetype",
}