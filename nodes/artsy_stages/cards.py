"""Character card loading and the Load Character Card node."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import yaml

# Pack root (contains character_card.yaml).
PACK_ROOT = Path(__file__).resolve().parents[2]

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


def empty_character_card() -> dict[str, Any]:
    """Return a deep copy of the empty character card template."""
    return copy.deepcopy(CHARACTER_CARD_TEMPLATE)


def resolve_card_path(path: str) -> Path:
    """Resolve a card path against cwd, then the pack root."""
    raw = (path or "").strip()
    if not raw:
        raise ValueError("Character card path is empty.")
    candidate = Path(raw).expanduser()
    if candidate.is_file():
        return candidate.resolve()
    if not candidate.is_absolute():
        pack_candidate = (PACK_ROOT / candidate).resolve()
        if pack_candidate.is_file():
            return pack_candidate
    raise FileNotFoundError(f"Character card not found: {raw}")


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


def load_character_card(path: str | Path) -> dict[str, Any]:
    """Load a character card YAML file and fill missing keys from the template."""
    card_path = resolve_card_path(str(path))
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
        return {
            "required": {
                "path": (
                    "STRING",
                    {
                        "default": "character_card.yaml",
                        "multiline": False,
                    },
                ),
            },
        }

    RETURN_TYPES = ("CHARACTER_CARD",)
    RETURN_NAMES = ("card",)
    FUNCTION = "load"
    CATEGORY = "ArtsyStages/Cards"

    def load(self, path: str) -> tuple[dict[str, Any]]:
        card = load_character_card(path)
        return (card,)

    @classmethod
    def IS_CHANGED(cls, path: str) -> float:
        try:
            return resolve_card_path(path).stat().st_mtime
        except (OSError, ValueError):
            return 0.0

    @classmethod
    def VALIDATE_INPUTS(cls, path: str) -> bool | str:
        try:
            resolve_card_path(path)
        except (OSError, ValueError) as exc:
            return str(exc)
        return True


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_LoadCharacterCard": LoadCharacterCard,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_LoadCharacterCard": "Load Character Card",
}
