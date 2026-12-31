"""Location card loading, saving, listing, and the Select Location node."""

from __future__ import annotations

import copy
import json
import random
import re
from pathlib import Path
from typing import Any

import yaml

from .cards import empty_character_card
from ..shared.config import PACK_ROOT, get_card_template_path, get_configured_dir, get_path_setting
from ..shared.favorites import (
    card_favorites_json_path,
    favorites_store_for_type_key,
    path_is_favorite,
    resolve_favorites_json_path,
    update_favorite_paths,
)
from ..generic.loras import format_lora_tag, parse_lora_tags, strip_lora_tags

CARD_EXTENSIONS = {".yaml", ".yml"}
_SAFE_SEGMENT = re.compile(r"[^A-Za-z0-9._ -]+")
DEFAULT_LOCATION_PROFILE = "illustrious"
LOCATION_PROFILES: dict[str, dict[str, str]] = {
    "illustrious": {
        "path_key": "location_cards",
        "favorites_file": "location_card_favorites.json",
        "catalog_key": "location_cards",
        "configured_path_hint": "/data/cards/illustrious/locations",
    },
    "krea2": {
        "path_key": "krea2_location_cards",
        "favorites_file": "krea2_location_card_favorites.json",
        "catalog_key": "krea2_location_cards",
        "configured_path_hint": "/data/cards/krea2/locations",
    },
}
_SAFE_ID = re.compile(r"[^A-Za-z0-9._-]+")
_EMPTY_LORA_TAG = re.compile(r"^<lora:\s*:?\s*[\d.]*\s*>$", re.IGNORECASE)

SOURCE_CHOICES = ("auto", "character", "card", "both")
PICK_CHOICES = ("first", "random", "index")

LOCATION_CARD_TEMPLATE: dict[str, Any] = {
    "id": "",
    "name": "",
    "lora": "",
    "locations": [""],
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


def _as_location_list(value: Any) -> list[str]:
    """Coerce location prompts without splitting on commas inside a prompt."""
    items: list[str] = []
    if isinstance(value, str):
        raw_items = [value]
    elif isinstance(value, list):
        raw_items = [_as_text(item) for item in value]
    elif isinstance(value, dict):
        raw_items = _as_location_list(value.get("list") or value.get("locations"))
    else:
        raw_items = []
    seen: set[str] = set()
    for item in raw_items:
        if not item or item in seen:
            continue
        seen.add(item)
        items.append(item)
    return items


def _mapping(value: Any) -> dict[str, Any]:
    """Return a dict or an empty mapping."""
    return value if isinstance(value, dict) else {}


def _posix_relative(path: Path, root: Path) -> str:
    """Return a forward-slash path relative to the cards directory."""
    return path.resolve().relative_to(root.resolve()).as_posix()


def empty_location_card() -> dict[str, Any]:
    """Return a deep copy of the empty location card template."""
    return copy.deepcopy(LOCATION_CARD_TEMPLATE)


def location_profile_info(profile: str) -> dict[str, str]:
    """Return path and catalog metadata for a location card library."""
    key = (profile or DEFAULT_LOCATION_PROFILE).strip()
    if key not in LOCATION_PROFILES:
        raise ValueError(f"Unknown location profile: {profile}")
    return LOCATION_PROFILES[key]


def favorites_path(profile: str = DEFAULT_LOCATION_PROFILE) -> Path:
    """Return the favorites JSON path for a location card library."""
    info = location_profile_info(profile)
    store = favorites_store_for_type_key(profile)
    return resolve_favorites_json_path(store, info["favorites_file"])


def get_location_cards_dir(profile: str = DEFAULT_LOCATION_PROFILE) -> Path:
    """Return the configured location cards directory, creating it if needed."""
    return get_configured_dir(location_profile_info(profile)["path_key"])


def get_location_cards_path_setting(profile: str = DEFAULT_LOCATION_PROFILE) -> str:
    """Return the configured location cards path string."""
    return get_path_setting(location_profile_info(profile)["path_key"])


def normalize_location_lora(value: Any) -> str:
    """Keep a usable location LoRA tag or filename, dropping empty placeholder tags."""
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


def normalize_location_card(loaded: dict[str, Any] | None, *, fallback_id: str = "") -> dict[str, Any]:
    """Fill defaults and coerce old or new location YAML into the current card shape."""
    source = loaded if isinstance(loaded, dict) else {}
    nested = _mapping(source.get("locations")) if isinstance(source.get("locations"), dict) else {}
    card = empty_location_card()
    card_id = _as_text(source.get("id")) or fallback_id
    card["id"] = card_id
    card["name"] = _as_text(source.get("name")) or card_id
    card["lora"] = normalize_location_lora(
        source.get("lora") or nested.get("default_lora") or nested.get("lora")
    )
    locations = _as_location_list(source.get("locations"))
    prompt = _as_text(source.get("prompt"))
    if prompt:
        locations = _as_location_list([prompt, *locations])
    card["locations"] = locations or [""]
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


def dump_location_card(card: dict[str, Any]) -> str:
    """Serialize a location card in the pack template layout."""
    normalized = normalize_location_card(card, fallback_id=_as_text(card.get("id")))
    locations = [item for item in normalized.get("locations") or [] if _as_text(item)]
    lines = [
        f"id: {_yaml_scalar(normalized['id'])}",
        f"name: {_yaml_scalar(normalized['name'])}",
        f"lora: {_yaml_scalar(normalized['lora'])}",
    ]
    lines.extend(_yaml_list("locations", locations or [""]))
    lines.extend(_yaml_list("tags", normalized.get("tags") or []))
    lines.append(f"notes: {_yaml_scalar(normalized['notes'])}")
    return "\n".join(lines) + "\n"


def get_template_yaml() -> str:
    """Return the location card template YAML text."""
    template_path = get_card_template_path("location_card.yaml")
    if template_path.is_file():
        return template_path.read_text(encoding="utf-8")
    return dump_location_card(empty_location_card())


def list_location_card_files(profile: str = DEFAULT_LOCATION_PROFILE) -> list[str]:
    """Return YAML card paths from the configured directory, including subfolders."""
    directory = get_location_cards_dir(profile).resolve()
    names = [
        _posix_relative(path, directory)
        for path in directory.rglob("*")
        if path.is_file() and path.suffix.lower() in CARD_EXTENSIONS
    ]
    names.sort(key=str.lower)
    return names


def list_location_card_folders(profile: str = DEFAULT_LOCATION_PROFILE) -> list[str]:
    """Return subfolder paths under the location cards directory."""
    directory = get_location_cards_dir(profile).resolve()
    folders = [
        _posix_relative(path, directory)
        for path in directory.rglob("*")
        if path.is_dir()
    ]
    folders.sort(key=str.lower)
    return folders


def resolve_location_card_path(
    relative_path: str,
    *,
    profile: str = DEFAULT_LOCATION_PROFILE,
    must_exist: bool = True,
) -> Path:
    """Resolve a card path inside the configured location cards directory."""
    raw = (relative_path or "").strip().replace("\\", "/")
    if not raw:
        raise ValueError("Location card path is empty.")
    cards_dir = get_location_cards_dir(profile).resolve()
    card_path = (cards_dir / raw).resolve()
    if not card_path.is_relative_to(cards_dir):
        raise ValueError(f"Location card path escapes the cards directory: {raw}")
    if card_path.suffix.lower() not in CARD_EXTENSIONS:
        raise ValueError("Location cards must use a .yaml or .yml extension.")
    if must_exist and not card_path.is_file():
        raise FileNotFoundError(f"Location card not found: {card_path}")
    return card_path


def sanitize_location_card_relative_path(folder: str, filename: str) -> str:
    """Build a safe relative card path from a folder and filename."""
    raw_name = Path((filename or "").strip()).name
    if not raw_name:
        raise ValueError("Location card filename is empty.")
    stem = Path(raw_name).stem.strip()
    suffix = Path(raw_name).suffix.lower() or ".yaml"
    if suffix not in CARD_EXTENSIONS:
        raise ValueError("Location cards must use a .yaml or .yml extension.")
    safe_stem = _SAFE_SEGMENT.sub("_", stem).strip(" ._")
    if not safe_stem:
        raise ValueError("Location card filename is invalid.")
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
        raise ValueError(f"Location card must be a YAML mapping: {card_path}")
    return data


def parse_location_card_yaml(yaml_text: str) -> dict[str, Any]:
    """Parse YAML text and require a mapping."""
    try:
        data = yaml.safe_load(yaml_text) if (yaml_text or "").strip() else {}
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid YAML: {exc}") from exc
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise ValueError("Location card YAML must be a mapping.")
    return data


def load_location_card(filename: str | Path, *, profile: str = DEFAULT_LOCATION_PROFILE) -> dict[str, Any]:
    """Load a location card YAML file and fill missing keys from the template."""
    card_path = resolve_location_card_path(str(filename), profile=profile)
    loaded = _read_yaml_mapping(card_path)
    return normalize_location_card(loaded, fallback_id=card_path.stem)


def read_location_card_text(relative_path: str, *, profile: str = DEFAULT_LOCATION_PROFILE) -> str:
    """Return the raw YAML text of a location card."""
    return resolve_location_card_path(relative_path, profile=profile).read_text(encoding="utf-8")


def validate_location_card(card: dict[str, Any], *, relative_path: str = "") -> dict[str, Any]:
    """Normalize a location card before saving."""
    normalized = normalize_location_card(card, fallback_id=Path(relative_path).stem)
    if not normalized["id"]:
        normalized["id"] = Path(relative_path).stem
    if normalized["id"]:
        normalized["id"] = sanitize_card_id(normalized["id"])
    if not normalized["name"]:
        normalized["name"] = normalized["id"]
    return normalized


def save_location_card_yaml(
    relative_path: str,
    yaml_text: str,
    *,
    profile: str = DEFAULT_LOCATION_PROFILE,
    overwrite: bool = False,
) -> str:
    """Validate and write location card YAML, preserving the pasted text after validation."""
    parsed = parse_location_card_yaml(yaml_text)
    card_path = resolve_location_card_path(relative_path, profile=profile, must_exist=False)
    cards_dir = get_location_cards_dir(profile)
    stored_path = (
        _posix_relative(card_path, cards_dir)
        if card_path.exists()
        else relative_path.replace("\\", "/")
    )
    validate_location_card(parsed, relative_path=stored_path)
    if card_path.exists() and not overwrite:
        raise FileExistsError(f"Location card already exists: {relative_path}")
    card_path.parent.mkdir(parents=True, exist_ok=True)
    text = yaml_text if yaml_text.endswith("\n") else f"{yaml_text}\n"
    card_path.write_text(text, encoding="utf-8")
    return _posix_relative(card_path, cards_dir)


def save_location_card(
    relative_path: str,
    card: dict[str, Any],
    *,
    profile: str = DEFAULT_LOCATION_PROFILE,
    overwrite: bool = False,
) -> str:
    """Write a normalized location card YAML file and return its relative path."""
    if not isinstance(card, dict):
        raise ValueError("Location card data must be a mapping.")
    card_path = resolve_location_card_path(relative_path, profile=profile, must_exist=False)
    cards_dir = get_location_cards_dir(profile)
    stored_path = relative_path.replace("\\", "/")
    normalized = validate_location_card(card, relative_path=stored_path)
    if card_path.exists() and not overwrite:
        raise FileExistsError(f"Location card already exists: {relative_path}")
    card_path.parent.mkdir(parents=True, exist_ok=True)
    card_path.write_text(dump_location_card(normalized), encoding="utf-8")
    return _posix_relative(card_path, cards_dir)


def load_favorite_paths(profile: str = DEFAULT_LOCATION_PROFILE) -> set[str]:
    """Load favorite card paths from disk."""
    path = favorites_path(profile)
    if not path.is_file():
        return set()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return set()
    if not isinstance(data, list):
        return set()
    return {str(item).replace("\\", "/") for item in data if str(item).strip()}


def save_favorite_paths(paths: set[str], profile: str = DEFAULT_LOCATION_PROFILE) -> None:
    """Persist favorite card paths."""
    info = location_profile_info(profile)
    store = favorites_store_for_type_key(profile)
    path = card_favorites_json_path(store, info["favorites_file"])
    path.parent.mkdir(parents=True, exist_ok=True)
    ordered = sorted(paths, key=str.lower)
    path.write_text(json.dumps(ordered, indent=2) + "\n", encoding="utf-8")


def set_location_card_favorite(
    relative_path: str,
    favorite: bool,
    *,
    profile: str = DEFAULT_LOCATION_PROFILE,
) -> bool:
    """Mark or unmark a card as favorite. Returns the stored favorite state."""
    card_path = resolve_location_card_path(relative_path, profile=profile)
    cards_dir = get_location_cards_dir(profile)
    stored = _posix_relative(card_path, cards_dir)
    favorites = update_favorite_paths(
        load_favorite_paths(profile),
        stored=stored,
        relative_path=relative_path,
        favorite=favorite,
    )
    save_favorite_paths(favorites, profile)
    return path_is_favorite(stored, favorites)


def delete_location_card(relative_path: str, *, profile: str = DEFAULT_LOCATION_PROFILE) -> str:
    """Delete a location card file and drop it from favorites."""
    card_path = resolve_location_card_path(relative_path, profile=profile)
    cards_dir = get_location_cards_dir(profile)
    stored = _posix_relative(card_path, cards_dir)
    card_path.unlink()
    favorites = update_favorite_paths(
        load_favorite_paths(profile),
        stored=stored,
        relative_path=relative_path,
        favorite=False,
    )
    save_favorite_paths(favorites, profile)
    return stored


def location_prompt_preview(card: dict[str, Any] | None) -> str:
    """Return a short location summary for picker rows."""
    if not isinstance(card, dict):
        return ""
    locations = _as_location_list(card.get("locations"))
    if not locations:
        return _as_text(card.get("lora"))
    extra = f" (+{len(locations) - 1})" if len(locations) > 1 else ""
    return f"{locations[0]}{extra}"


def summarize_location_card(relative_path: str, *, profile: str = DEFAULT_LOCATION_PROFILE) -> dict[str, Any]:
    """Return list metadata for one location card, including invalid files."""
    favorites = load_favorite_paths(profile)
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
        "prompt": "",
        "count": 0,
    }
    try:
        card = load_location_card(relative_path, profile=profile)
        summary["id"] = str(card.get("id") or summary["id"])
        summary["name"] = str(card.get("name") or summary["name"])
        summary["tags"] = list(card.get("tags") or [])
        summary["lora"] = str(card.get("lora") or "")
        summary["prompt"] = location_prompt_preview(card)
        summary["count"] = len(_as_location_list(card.get("locations")))
    except (OSError, ValueError, yaml.YAMLError) as exc:
        summary["error"] = str(exc)
    return summary


def _build_location_catalog(*, profile: str, include_template: bool) -> dict[str, Any]:
    info = location_profile_info(profile)
    cards = [summarize_location_card(path, profile=profile) for path in list_location_card_files(profile)]
    cards.sort(key=lambda item: (not item["favorite"], item["name"].lower(), item["path"].lower()))
    return {
        "profile": profile,
        "configured_path": get_location_cards_path_setting(profile),
        "configured_path_hint": info["configured_path_hint"],
        "directory": str(get_location_cards_dir(profile)),
        "config_file": str(PACK_ROOT / "config.yaml"),
        "template_file": str(get_card_template_path("location_card.yaml")),
        "cards": cards,
        "folders": list_location_card_folders(profile),
        "template": empty_location_card() if include_template else {},
        "template_yaml": get_template_yaml() if include_template else "",
    }


def list_location_cards(
    *,
    profile: str = DEFAULT_LOCATION_PROFILE,
    refresh: bool = False,
    include_template: bool = True,
) -> dict[str, Any]:
    """Return picker payload: cards, folders, and path configuration."""
    from ..shared.card_catalog_cache import cached_catalog_list

    catalog_key = location_profile_info(profile)["catalog_key"]
    return cached_catalog_list(
        catalog_key,
        refresh=refresh,
        build=lambda: _build_location_catalog(profile=profile, include_template=include_template),
        load_favorites=lambda: load_favorite_paths(profile),
        variant=f"tpl={int(include_template)}",
    )


def location_card_lora_stack(card: dict[str, Any] | None) -> dict[str, Any]:
    """Build a LoRA stack from a location card default LoRA tag."""
    from ..generic.loras import add_lora_text, empty_lora_stack

    stack = empty_lora_stack()
    if not isinstance(card, dict):
        return stack
    lora_text = normalize_location_lora(card.get("lora"))
    if lora_text:
        add_lora_text(stack, "location", lora_text)
    return stack


def character_locations(character_card: dict[str, Any] | None) -> list[str]:
    """Return non-empty locations stored on a character card."""
    if not isinstance(character_card, dict):
        return []
    locations = character_card.get("locations")
    if isinstance(locations, dict):
        return _as_location_list(locations.get("list"))
    return _as_location_list(locations)


def resolve_location_source(source: str, *, has_card: bool) -> str:
    """Resolve auto source to card or character depending on whether a card is selected."""
    value = _as_text(source).lower() or "auto"
    if value not in SOURCE_CHOICES:
        raise ValueError(f"Unknown location source: {source}")
    if value == "auto":
        return "card" if has_card else "character"
    return value


def collect_location_choices(
    character_card: dict[str, Any] | None,
    location_card: dict[str, Any] | None,
    *,
    source: str = "auto",
    has_card: bool = False,
) -> list[str]:
    """Collect candidate location prompts from the character card, location card, or both."""
    resolved = resolve_location_source(source, has_card=has_card)
    choices: list[str] = []
    if resolved in {"character", "both"}:
        choices.extend(character_locations(character_card))
    if resolved in {"card", "both"}:
        card = location_card if isinstance(location_card, dict) else {}
        choices.extend(_as_location_list(card.get("locations")))
    return _as_location_list(choices)


def pick_location(
    choices: list[str],
    *,
    pick: str = "first",
    seed: int = 0,
    index: int = 0,
    override: str = "",
) -> str:
    """Choose one location prompt from a list."""
    wanted = _as_text(override)
    if wanted:
        return wanted
    items = _as_location_list(choices)
    if not items:
        return ""
    mode = _as_text(pick).lower() or "first"
    if mode not in PICK_CHOICES:
        raise ValueError(f"Unknown location pick mode: {pick}")
    if mode == "random":
        return random.Random(int(seed)).choice(items)
    if mode == "index":
        position = int(index)
        if position < 0 or position >= len(items):
            raise ValueError(f"Location index {position} is out of range for {len(items)} location(s).")
        return items[position]
    return items[0]


def apply_location_card(
    character_card: dict[str, Any] | None,
    location_card: dict[str, Any] | None,
    *,
    source: str = "auto",
    pick: str = "first",
    seed: int = 0,
    index: int = 0,
    location: str = "",
    has_card: bool = False,
) -> tuple[dict[str, Any], dict[str, Any], str]:
    """Copy a character card, choose a location, and write the resolved location onto the card."""
    result = copy.deepcopy(character_card) if isinstance(character_card, dict) else empty_character_card()
    card = (
        normalize_location_card(location_card, fallback_id=_as_text((location_card or {}).get("id")))
        if isinstance(location_card, dict)
        else empty_location_card()
    )
    choices = collect_location_choices(
        result,
        card if has_card else None,
        source=source,
        has_card=has_card,
    )
    chosen = pick_location(choices, pick=pick, seed=seed, index=index, override=location)
    existing = result.get("locations") if isinstance(result.get("locations"), dict) else {}
    default_lora = _as_text(card.get("lora")) or _as_text(existing.get("default_lora"))
    original = character_locations(result)
    result["locations"] = {
        "default_lora": default_lora,
        "list": [chosen] if chosen else (original or [""]),
        "selected": chosen,
        "card_id": _as_text(card.get("id")) if has_card else "",
    }
    return result, card, chosen


class SelectLocation:
    """Pick a location and write it onto a piped character card."""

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
                "source": (
                    list(SOURCE_CHOICES),
                    {
                        "default": "auto",
                        "tooltip": "auto uses the selected location card, or the character card locations when no card is selected.",
                    },
                ),
                "pick": (
                    list(PICK_CHOICES),
                    {
                        "default": "first",
                        "tooltip": "How to choose one location from the collected list.",
                    },
                ),
                "seed": (
                    "INT",
                    {
                        "default": 0,
                        "min": 0,
                        "max": 0xFFFFFFFFFFFFFFFF,
                        "tooltip": "Seed used when pick is random.",
                    },
                ),
                "index": (
                    "INT",
                    {
                        "default": 0,
                        "min": 0,
                        "max": 9999,
                        "tooltip": "Zero-based location index used when pick is index.",
                    },
                ),
                "location": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": False,
                        "tooltip": "Optional location override. When set, this prompt is used instead of the picked list item.",
                    },
                ),
            },
            "optional": {
                "character_card": ("CHARACTER_CARD",),
            },
        }

    RETURN_TYPES = ("CHARACTER_CARD", "LOCATION_CARD", "STRING")
    RETURN_NAMES = ("card", "location_card", "location")
    FUNCTION = "select"
    CATEGORY = "ArtsyStages/Cards"

    def select(
        self,
        card: str,
        source: str = "auto",
        pick: str = "first",
        seed: int = 0,
        index: int = 0,
        location: str = "",
        character_card: dict[str, Any] | None = None,
    ) -> tuple[dict[str, Any], dict[str, Any], str]:
        has_card = bool(_as_text(card))
        raw = load_location_card(card) if has_card else empty_location_card()
        overridden, location_card, chosen = apply_location_card(
            character_card,
            raw,
            source=source,
            pick=pick,
            seed=seed,
            index=index,
            location=location,
            has_card=has_card,
        )
        return (overridden, location_card, chosen)

    @classmethod
    def IS_CHANGED(
        cls,
        card: str,
        source: str = "auto",
        pick: str = "first",
        seed: int = 0,
        index: int = 0,
        location: str = "",
        character_card: dict[str, Any] | None = None,
    ) -> str:
        try:
            mtime = resolve_location_card_path(card).stat().st_mtime if _as_text(card) else 0.0
        except (OSError, ValueError):
            mtime = 0.0
        return f"{mtime}:{_as_text(source)}:{_as_text(pick)}:{int(seed)}:{int(index)}:{_as_text(location)}"

    @classmethod
    def VALIDATE_INPUTS(
        cls,
        card: str,
        source: str = "auto",
        pick: str = "first",
        seed: int = 0,
        index: int = 0,
        location: str = "",
        character_card: dict[str, Any] | None = None,
    ) -> bool | str:
        try:
            has_card = bool(_as_text(card))
            resolved = resolve_location_source(source, has_card=has_card)
            if _as_text(pick).lower() not in PICK_CHOICES:
                return f"Unknown location pick mode: {pick}"
            if resolved == "card" and not has_card:
                return "Select a location card, or set source to character."
            if has_card:
                resolve_location_card_path(card)
        except (OSError, ValueError) as exc:
            return str(exc)
        return True


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_SelectLocation": SelectLocation,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_SelectLocation": "Select Location (Illustrious)",
}
