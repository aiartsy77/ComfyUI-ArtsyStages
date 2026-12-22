"""Character card loading and the Load Character Card node."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import yaml

from .config import get_character_cards_dir

# Empty defaults matching character_card.yaml.
CHARACTER_CARD_TEMPLATE: dict[str, Any] = {
    "id": "",
    "name": "",
    "lora": "",
    "trigger": "",
    "prefix": "",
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


def empty_character_card() -> dict[str, Any]:
    """Return a deep copy of the empty character card template."""
    return copy.deepcopy(CHARACTER_CARD_TEMPLATE)


def list_character_card_files() -> list[str]:
    """Return YAML filenames from the configured character cards directory."""
    directory = get_character_cards_dir()
    names = [
        path.name
        for path in directory.iterdir()
        if path.is_file() and path.suffix.lower() in CARD_EXTENSIONS
    ]
    names.sort(key=str.lower)
    return names


def resolve_card_path(filename: str) -> Path:
    """Resolve a card filename inside the configured character cards directory."""
    raw = (filename or "").strip()
    if not raw:
        raise ValueError("Character card filename is empty.")
    # Keep selection inside the cards folder; ignore any directory parts.
    name = Path(raw).name
    cards_dir = get_character_cards_dir().resolve()
    card_path = (cards_dir / name).resolve()
    if not card_path.is_relative_to(cards_dir):
        raise ValueError(f"Character card path escapes the cards directory: {raw}")
    if not card_path.is_file():
        raise FileNotFoundError(f"Character card not found: {card_path}")
    return card_path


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


def load_character_card(filename: str | Path) -> dict[str, Any]:
    """Load a character card YAML file and fill missing keys from the template."""
    card_path = resolve_card_path(str(filename))
    with card_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise ValueError(f"Character card must be a YAML mapping: {card_path}")
    return _apply_defaults(CHARACTER_CARD_TEMPLATE, data)


class LoadCharacterCard:
    """ComfyUI node that loads a YAML character card into a dictionary."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        files = list_character_card_files()
        if not files:
            files = [""]
        return {
            "required": {
                "card": (files,),
            },
        }

    RETURN_TYPES = ("CHARACTER_CARD",)
    RETURN_NAMES = ("card",)
    FUNCTION = "load"
    CATEGORY = "ArtsyStages/Cards"

    def load(self, card: str) -> tuple[dict[str, Any]]:
        loaded = load_character_card(card)
        return (loaded,)

    @classmethod
    def IS_CHANGED(cls, card: str) -> float:
        try:
            return resolve_card_path(card).stat().st_mtime
        except (OSError, ValueError):
            return 0.0

    @classmethod
    def VALIDATE_INPUTS(cls, card: str) -> bool | str:
        try:
            resolve_card_path(card)
        except (OSError, ValueError) as exc:
            return str(exc)
        return True


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_LoadCharacterCard": LoadCharacterCard,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_LoadCharacterCard": "Load Character Card",
}
