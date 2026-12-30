"""Perspective, expression, and pose card loading, saving, listing, and load nodes."""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from typing import Any

import yaml

from ..shared.config import (
    GENERIC_TEMPLATE_DIR,
    ILLUSTRIOUS_TEMPLATE_DIR,
    PACK_ROOT,
    get_card_template_path,
    get_configured_dir,
    get_openpose_dir,
    get_path_setting,
)
from ..shared.favorites import path_is_favorite, update_favorite_paths

CARD_EXTENSIONS = {".yaml", ".yml"}
_SAFE_SEGMENT = re.compile(r"[^A-Za-z0-9._ -]+")
_SAFE_ID = re.compile(r"[^A-Za-z0-9._-]+")

VISIBLE_TEMPLATE = {"front": False, "rear": False}
FRAMING_TEMPLATE = {
    "face": False,
    "torso": False,
    "hips": False,
    "thighs": False,
    "legs": False,
    "full_body": False,
}

PERSPECTIVE_VIEW_TEMPLATE: dict[str, Any] = {
    "id": "",
    "name": "",
    "kind": "view",
    "prompt": "",
    "zoom": 4,
    "facing": "front",
    "visible": {"front": True, "rear": False},
    "framing": {
        "face": False,
        "torso": True,
        "hips": True,
        "thighs": False,
        "legs": False,
        "full_body": False,
    },
    "tags": [],
    "notes": "",
}

EXPRESSION_PROMPT_TEMPLATE: dict[str, Any] = {
    "id": "",
    "name": "",
    "kind": "prompt",
    "prompt": "",
    "tags": [],
    "notes": "",
}

BASE_PROMPT_TEMPLATE: dict[str, Any] = {
    "id": "",
    "name": "",
    "kind": "image",
    "prompt": "",
    "tags": [],
    "notes": "",
}

POSE_PROMPT_TEMPLATE: dict[str, Any] = {
    "id": "",
    "name": "",
    "kind": "prompt",
    "prompt": "",
    "lora": "",
    "trigger": "",
    "openpose": "",
    "override_perspective": False,
    "zoom": 0,
    "visible": dict(VISIBLE_TEMPLATE),
    "framing": dict(FRAMING_TEMPLATE),
    "tags": [],
    "notes": "",
}

GROUP_TEMPLATE: dict[str, Any] = {
    "id": "",
    "name": "",
    "kind": "group",
    "members": [],
    "tags": [],
    "notes": "",
}

GENERIC_SCENE_PROMPT_TEMPLATE: dict[str, Any] = {
    "id": "",
    "name": "",
    "kind": "prompt",
    "prompt": "",
    "tags": [],
    "notes": "",
}

GENERIC_PERSPECTIVE_TEMPLATE: dict[str, Any] = {
    "id": "",
    "name": "",
    "kind": "view",
    "prompt": "",
    "tags": [],
    "notes": "",
}

CARD_TYPES: dict[str, dict[str, Any]] = {
    "perspective": {
        "path_key": "perspective_cards",
        "template_file": "perspective_card.yaml",
        "default_kind": "view",
        "kinds": {"view", "group"},
        "label": "perspective",
        "output_type": "PERSPECTIVE_CARD",
        "node_class": "ArtsyStages_LoadPerspectiveCard",
        "display_name": "Load Perspective Card",
        "favorites_file": "perspective_card_favorites.json",
    },
    "expression": {
        "path_key": "expression_cards",
        "template_file": "expression_card.yaml",
        "default_kind": "prompt",
        "kinds": {"prompt", "group"},
        "label": "expression",
        "output_type": "EXPRESSION_CARD",
        "node_class": "ArtsyStages_LoadExpressionCard",
        "display_name": "Load Expression Card",
        "favorites_file": "expression_card_favorites.json",
    },
    "pose": {
        "path_key": "pose_cards",
        "template_file": "pose_card.yaml",
        "default_kind": "prompt",
        "kinds": {"prompt", "lora", "openpose", "group"},
        "label": "pose",
        "output_type": "POSE_CARD",
        "node_class": "ArtsyStages_LoadPoseCard",
        "display_name": "Load Pose Card",
        "favorites_file": "pose_card_favorites.json",
    },
    "generic_perspective": {
        "path_key": "generic_perspective_cards",
        "template_file": "perspective_card.yaml",
        "default_kind": "view",
        "kinds": {"view", "group"},
        "label": "generic perspective",
        "output_type": "PERSPECTIVE_CARD",
        "node_class": "ArtsyStages_LoadGenericPerspectiveCard",
        "display_name": "Load Generic Perspective Card",
        "favorites_file": "generic_perspective_card_favorites.json",
    },
    "generic_expression": {
        "path_key": "generic_expression_cards",
        "template_file": "expression_card.yaml",
        "default_kind": "prompt",
        "kinds": {"prompt", "group"},
        "label": "generic expression",
        "output_type": "EXPRESSION_CARD",
        "node_class": "ArtsyStages_LoadGenericExpressionCard",
        "display_name": "Load Generic Expression Card",
        "favorites_file": "generic_expression_card_favorites.json",
    },
    "generic_pose": {
        "path_key": "generic_pose_cards",
        "template_file": "pose_card.yaml",
        "default_kind": "prompt",
        "kinds": {"prompt", "group"},
        "label": "generic pose",
        "output_type": "POSE_CARD",
        "node_class": "ArtsyStages_LoadGenericPoseCard",
        "display_name": "Load Generic Pose Card",
        "favorites_file": "generic_pose_card_favorites.json",
    },
    "base_prompt": {
        "path_key": "base_prompt_cards",
        "template_file": "base_prompt_card.yaml",
        "default_kind": "image",
        "kinds": {"image", "face", "negative", "eye"},
        "label": "base prompt",
        "output_type": "BASE_PROMPT_CARD",
        "node_class": "ArtsyStages_LoadBasePromptCard",
        "display_name": "Load Base Prompt Card",
        "favorites_file": "base_prompt_card_favorites.json",
    },
    "style_prompt": {
        "path_key": "style_prompt_cards",
        "template_file": "style_prompt_card.yaml",
        "default_kind": "prompt",
        "kinds": {"prompt"},
        "label": "style prompt",
        "output_type": "STYLE_PROMPT_CARD",
        "node_class": "ArtsyStages_LoadStylePromptCard",
        "display_name": "Load Style Prompt Card",
        "favorites_file": "style_prompt_card_favorites.json",
    },
    "krea2_base_prompt": {
        "path_key": "krea2_base_prompt_cards",
        "template_file": "base_prompt_card.yaml",
        "default_kind": "image",
        "kinds": {"image", "face", "negative", "eye"},
        "label": "Krea 2 base prompt",
        "output_type": "BASE_PROMPT_CARD",
        "node_class": "ArtsyStages_LoadKrea2BasePromptCard",
        "display_name": "Load Krea 2 Base Prompt Card",
        "favorites_file": "krea2_base_prompt_card_favorites.json",
    },
    "krea2_style_prompt": {
        "path_key": "krea2_style_prompt_cards",
        "template_file": "style_prompt_card.yaml",
        "default_kind": "prompt",
        "kinds": {"prompt"},
        "label": "Krea 2 style prompt",
        "output_type": "STYLE_PROMPT_CARD",
        "node_class": "ArtsyStages_LoadKrea2StylePromptCard",
        "display_name": "Load Krea 2 Style Prompt Card",
        "favorites_file": "krea2_style_prompt_card_favorites.json",
    },
    "minimax_h3_image_base_prompt": {
        "path_key": "minimax_h3_image_base_prompt_cards",
        "template_file": "base_prompt_card.yaml",
        "default_kind": "image",
        "kinds": {"image", "face", "negative", "eye"},
        "label": "MiniMax H3 base prompt",
        "output_type": "BASE_PROMPT_CARD",
        "node_class": "ArtsyStages_LoadMinimaxH3ImageBasePromptCard",
        "display_name": "Load MiniMax H3 Image Base Prompt Card",
        "favorites_file": "minimax_h3_image_base_prompt_card_favorites.json",
    },
    "minimax_h3_image_style_prompt": {
        "path_key": "minimax_h3_image_style_prompt_cards",
        "template_file": "style_prompt_card.yaml",
        "default_kind": "prompt",
        "kinds": {"prompt"},
        "label": "MiniMax H3 style prompt",
        "output_type": "STYLE_PROMPT_CARD",
        "node_class": "ArtsyStages_LoadMinimaxH3ImageStylePromptCard",
        "display_name": "Load MiniMax H3 Image Style Prompt Card",
        "favorites_file": "minimax_h3_image_style_prompt_card_favorites.json",
    },
    "extra": {
        "path_key": "extra_cards",
        "template_file": "extra_card.yaml",
        "default_kind": "prompt",
        "kinds": {"prompt"},
        "label": "extra",
        "output_type": "EXTRA_CARD",
        "node_class": "ArtsyStages_LoadExtraCard",
        "display_name": "Load Extra Card",
        "favorites_file": "extra_card_favorites.json",
    },
}

FACING_VALUES = {"front", "rear", "side", "three_quarter"}
BASE_PROMPT_CARD_TYPES = {"base_prompt", "krea2_base_prompt", "minimax_h3_image_base_prompt"}
STYLE_PROMPT_CARD_TYPES = {"style_prompt", "krea2_style_prompt", "minimax_h3_image_style_prompt"}
PROMPT_ONLY_CARD_TYPES = {"expression", "extra"} | STYLE_PROMPT_CARD_TYPES


def _as_text(value: Any) -> str:
    """Coerce a YAML scalar to a stripped string."""
    if value is None:
        return ""
    return str(value).strip()


def _as_bool(value: Any, default: bool = False) -> bool:
    """Coerce common YAML truthy values to bool."""
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    if isinstance(value, (int, float)):
        return bool(value)
    text = str(value).strip().lower()
    if text in {"true", "yes", "1", "on"}:
        return True
    if text in {"false", "no", "0", "off", ""}:
        return False
    return default


def _as_int(value: Any, default: int = 0) -> int:
    """Coerce a YAML scalar to int."""
    if isinstance(value, bool) or value is None:
        return default
    try:
        return int(value)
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


def _mapping(value: Any) -> dict[str, Any]:
    """Return a dict or an empty mapping."""
    return value if isinstance(value, dict) else {}


def _posix_relative(path: Path, root: Path) -> str:
    """Return a forward-slash path relative to the cards directory."""
    return path.resolve().relative_to(root.resolve()).as_posix()


def card_type_info(card_type: str) -> dict[str, Any]:
    """Return metadata for a scene card type."""
    if card_type not in CARD_TYPES:
        raise ValueError(f"Unknown scene card type: {card_type}")
    return CARD_TYPES[card_type]


def scene_card_template_path(card_type: str, template_file: str) -> Path:
    """Return the on-disk template path for a scene card type."""
    if card_type.startswith("generic_"):
        return GENERIC_TEMPLATE_DIR / template_file
    return ILLUSTRIOUS_TEMPLATE_DIR / template_file


def get_scene_cards_dir(card_type: str) -> Path:
    """Return the configured directory for a scene card type."""
    return get_configured_dir(card_type_info(card_type)["path_key"])


def get_scene_cards_path_setting(card_type: str) -> str:
    """Return the configured path string for a scene card type."""
    return get_path_setting(card_type_info(card_type)["path_key"])


def empty_scene_card(card_type: str, kind: str | None = None) -> dict[str, Any]:
    """Return an empty card of the requested type and kind."""
    info = card_type_info(card_type)
    chosen = kind or info["default_kind"]
    if chosen == "group":
        return copy.deepcopy(GROUP_TEMPLATE)
    if card_type == "perspective":
        return copy.deepcopy(PERSPECTIVE_VIEW_TEMPLATE)
    if card_type == "generic_perspective":
        return copy.deepcopy(GENERIC_PERSPECTIVE_TEMPLATE)
    if card_type in {"generic_pose", "generic_expression"}:
        card = copy.deepcopy(GENERIC_SCENE_PROMPT_TEMPLATE)
        if chosen == "view":
            card["kind"] = "view"
        return card
    if card_type in PROMPT_ONLY_CARD_TYPES:
        return copy.deepcopy(EXPRESSION_PROMPT_TEMPLATE)
    if card_type in BASE_PROMPT_CARD_TYPES:
        card = copy.deepcopy(BASE_PROMPT_TEMPLATE)
        if chosen in {"image", "face"}:
            card["kind"] = chosen
        return card
    card = copy.deepcopy(POSE_PROMPT_TEMPLATE)
    if chosen in {"lora", "openpose"}:
        card["kind"] = chosen
    return card


def list_scene_card_files(card_type: str) -> list[str]:
    """Return YAML card paths from the configured directory, including subfolders."""
    directory = get_scene_cards_dir(card_type).resolve()
    names = [
        _posix_relative(path, directory)
        for path in directory.rglob("*")
        if path.is_file() and path.suffix.lower() in CARD_EXTENSIONS
    ]
    names.sort(key=str.lower)
    return names


def list_scene_card_folders(card_type: str) -> list[str]:
    """Return subfolder paths under a scene cards directory."""
    directory = get_scene_cards_dir(card_type).resolve()
    folders = [
        _posix_relative(path, directory)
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


def parse_scene_card_yaml(yaml_text: str) -> dict[str, Any]:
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


def _normalize_visible(value: Any, defaults: dict[str, bool]) -> dict[str, bool]:
    """Fill visible.front/rear flags."""
    loaded = _mapping(value)
    return {
        "front": _as_bool(loaded.get("front"), defaults["front"]),
        "rear": _as_bool(loaded.get("rear"), defaults["rear"]),
    }


def _normalize_framing(value: Any, defaults: dict[str, bool]) -> dict[str, bool]:
    """Fill framing flags."""
    loaded = _mapping(value)
    return {key: _as_bool(loaded.get(key), defaults[key]) for key in FRAMING_TEMPLATE}


def infer_kind(card_type: str, loaded: dict[str, Any]) -> str:
    """Infer a card kind from explicit data or obvious fields."""
    info = card_type_info(card_type)
    kind = _as_text(loaded.get("kind")).lower()
    if kind in info["kinds"]:
        return kind
    if _as_str_list(loaded.get("members")):
        return "group"
    if card_type in BASE_PROMPT_CARD_TYPES:
        target = _as_text(loaded.get("target") or loaded.get("kind")).lower()
        return target if target in info["kinds"] else info["default_kind"]
    if card_type in {"generic_pose", "generic_expression", "generic_perspective"}:
        return kind if kind in info["kinds"] else info["default_kind"]
    if card_type == "pose":
        if _as_text(loaded.get("openpose") or loaded.get("openpose_path")):
            return "openpose"
        if _as_text(loaded.get("lora")) or "<lora:" in _as_text(loaded.get("prompt")).lower():
            return "lora"
        return "prompt"
    return info["default_kind"]


def normalize_scene_card(card_type: str, loaded: dict[str, Any], *, fallback_id: str = "") -> dict[str, Any]:
    """Fill defaults and coerce a loaded mapping into a complete scene card."""
    source = loaded if isinstance(loaded, dict) else {}
    kind = infer_kind(card_type, source)
    card = empty_scene_card(card_type, kind)
    card_id = _as_text(source.get("id")) or fallback_id
    card["id"] = card_id
    card["name"] = _as_text(source.get("name")) or card_id
    card["kind"] = kind
    card["tags"] = _as_str_list(source.get("tags"))
    card["notes"] = _as_text(source.get("notes"))
    if kind == "group":
        card["members"] = _as_str_list(source.get("members"))
        return card
    card["prompt"] = _as_text(source.get("prompt"))
    if card_type in BASE_PROMPT_CARD_TYPES:
        if card_type == "base_prompt":
            card["upscale_backend"] = _as_text(source.get("upscale_backend"))
        return card
    if card_type in {"generic_pose", "generic_expression", "generic_perspective"}:
        return card
    if card_type == "perspective":
        facing = _as_text(source.get("facing")).lower() or "front"
        card["facing"] = facing if facing in FACING_VALUES else "front"
        card["zoom"] = _as_int(source.get("zoom"), 4)
        card["visible"] = _normalize_visible(source.get("visible"), PERSPECTIVE_VIEW_TEMPLATE["visible"])
        card["framing"] = _normalize_framing(source.get("framing"), PERSPECTIVE_VIEW_TEMPLATE["framing"])
        return card
    if card_type in PROMPT_ONLY_CARD_TYPES:
        return card
    card["lora"] = _as_text(source.get("lora"))
    card["trigger"] = _as_text(source.get("trigger"))
    card["openpose"] = _as_text(source.get("openpose") or source.get("openpose_path"))
    card["override_perspective"] = _as_bool(source.get("override_perspective"), False)
    card["zoom"] = _as_int(source.get("zoom"), 0)
    card["visible"] = _normalize_visible(source.get("visible"), VISIBLE_TEMPLATE)
    card["framing"] = _normalize_framing(source.get("framing"), FRAMING_TEMPLATE)
    return card


def _yaml_scalar(value: Any) -> str:
    """Dump a scalar with stable quoting."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    dumped = yaml.safe_dump(
        "" if value is None else str(value),
        default_style='"',
        allow_unicode=True,
        width=1000,
    ).strip()
    return dumped


def _yaml_block(value: str) -> str:
    """Dump multiline text as a literal block, or a quoted scalar if single-line."""
    text = (value or "").replace("\r\n", "\n")
    if "\n" not in text:
        return _yaml_scalar(text)
    indented = "\n".join(("  " + line) if line else "" for line in text.split("\n"))
    return "|\n" + indented


def _yaml_list(name: str, items: list[str], indent: int = 0) -> list[str]:
    """Dump a string list, using [] when empty."""
    pad = " " * indent
    if not items:
        return [f"{pad}{name}: []"]
    lines = [f"{pad}{name}:"]
    for item in items:
        lines.append(f"{pad}  - {_yaml_scalar(item)}")
    return lines


def dump_scene_card(card_type: str, card: dict[str, Any]) -> str:
    """Serialize a scene card in the pack template layout."""
    normalized = normalize_scene_card(card_type, card, fallback_id=_as_text(card.get("id")))
    lines = [
        f"id: {_yaml_scalar(normalized['id'])}",
        f"name: {_yaml_scalar(normalized['name'])}",
        f"kind: {_yaml_scalar(normalized['kind'])}",
    ]
    if normalized["kind"] == "group":
        lines.extend(_yaml_list("members", normalized.get("members") or []))
        lines.extend(_yaml_list("tags", normalized.get("tags") or []))
        lines.append(f"notes: {_yaml_scalar(normalized['notes'])}")
        return "\n".join(lines) + "\n"
    if card_type in BASE_PROMPT_CARD_TYPES:
        lines.append(f"prompt: {_yaml_block(normalized['prompt'])}")
        lines.extend(_yaml_list("tags", normalized.get("tags") or []))
        lines.append(f"notes: {_yaml_scalar(normalized['notes'])}")
        return "\n".join(lines) + "\n"
    if card_type == "extra":
        lines.append(f"prompt: {_yaml_block(normalized['prompt'])}")
        lines.extend(_yaml_list("tags", normalized.get("tags") or []))
        lines.append(f"notes: {_yaml_scalar(normalized['notes'])}")
        return "\n".join(lines) + "\n"
    if card_type in {"generic_pose", "generic_expression", "generic_perspective"}:
        lines.append(f"prompt: {_yaml_block(normalized['prompt'])}")
        lines.extend(_yaml_list("tags", normalized.get("tags") or []))
        lines.append(f"notes: {_yaml_scalar(normalized['notes'])}")
        return "\n".join(lines) + "\n"
    lines.append(f"prompt: {_yaml_scalar(normalized['prompt'])}")
    if card_type == "perspective":
        lines.extend(
            [
                f"zoom: {int(normalized['zoom'])}",
                f"facing: {_yaml_scalar(normalized['facing'])}",
                "visible:",
                f"  front: {_yaml_scalar(normalized['visible']['front'])}",
                f"  rear: {_yaml_scalar(normalized['visible']['rear'])}",
                "framing:",
            ]
        )
        for key, flag in normalized["framing"].items():
            lines.append(f"  {key}: {_yaml_scalar(flag)}")
    elif card_type == "pose":
        lines.extend(
            [
                f"lora: {_yaml_scalar(normalized['lora'])}",
                f"trigger: {_yaml_scalar(normalized['trigger'])}",
                f"openpose: {_yaml_scalar(normalized['openpose'])}",
                f"override_perspective: {_yaml_scalar(normalized['override_perspective'])}",
                f"zoom: {int(normalized['zoom'])}",
                "visible:",
                f"  front: {_yaml_scalar(normalized['visible']['front'])}",
                f"  rear: {_yaml_scalar(normalized['visible']['rear'])}",
                "framing:",
            ]
        )
        for key, flag in normalized["framing"].items():
            lines.append(f"  {key}: {_yaml_scalar(flag)}")
    lines.extend(_yaml_list("tags", normalized.get("tags") or []))
    lines.append(f"notes: {_yaml_scalar(normalized['notes'])}")
    return "\n".join(lines) + "\n"


def get_template_yaml(card_type: str) -> str:
    """Return the scene card template YAML text."""
    info = card_type_info(card_type)
    template_path = scene_card_template_path(card_type, info["template_file"])
    if template_path.is_file():
        return template_path.read_text(encoding="utf-8")
    return dump_scene_card(card_type, empty_scene_card(card_type))


def load_scene_card(card_type: str, filename: str | Path) -> dict[str, Any]:
    """Load a scene card YAML file and fill missing keys from the template."""
    card_path = resolve_scene_card_path(card_type, str(filename))
    loaded = _read_yaml_mapping(card_path)
    return normalize_scene_card(card_type, loaded, fallback_id=card_path.stem)


def load_upscale_prompt_card(filename: str | Path) -> dict[str, Any]:
    """Load a non-Illustrious upscale prompt card from cards/upscale."""
    from ..shared.config import resolve_upscale_prompt_card_path

    card_path = resolve_upscale_prompt_card_path(filename)
    loaded = _read_yaml_mapping(card_path)
    return normalize_scene_card("base_prompt", loaded, fallback_id=card_path.stem)


def read_scene_card_text(card_type: str, relative_path: str) -> str:
    """Return the raw YAML text of a scene card."""
    return resolve_scene_card_path(card_type, relative_path).read_text(encoding="utf-8")


def index_scene_cards(card_type: str) -> dict[str, dict[str, Any]]:
    """Index cards of one type by id. Duplicate ids raise an error."""
    index: dict[str, dict[str, Any]] = {}
    duplicates: dict[str, list[str]] = {}
    for relative_path in list_scene_card_files(card_type):
        try:
            card = load_scene_card(card_type, relative_path)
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


def find_scene_card_by_id(card_type: str, card_id: str) -> dict[str, Any]:
    """Load one scene card by id."""
    wanted = _as_text(card_id)
    if not wanted:
        raise ValueError(f"{card_type.capitalize()} id is empty.")
    index = index_scene_cards(card_type)
    card = index.get(wanted)
    if card is None:
        raise FileNotFoundError(f"{card_type.capitalize()} card id not found: {wanted}")
    return card


def validate_scene_card(
    card_type: str,
    card: dict[str, Any],
    *,
    relative_path: str = "",
) -> dict[str, Any]:
    """Normalize and validate a scene card before saving."""
    normalized = normalize_scene_card(card_type, card, fallback_id=Path(relative_path).stem)
    normalized["id"] = sanitize_card_id(normalized["id"] or Path(relative_path).stem)
    if not normalized["name"]:
        normalized["name"] = normalized["id"]
    info = card_type_info(card_type)
    if normalized["kind"] not in info["kinds"]:
        raise ValueError(f"Invalid {card_type} kind: {normalized['kind']}")
    index = {}
    try:
        index = index_scene_cards(card_type)
    except ValueError:
        # Duplicate ids are reported separately when resolving; saving still checks others.
        index = {}
        for path in list_scene_card_files(card_type):
            try:
                existing = load_scene_card(card_type, path)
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
    if normalized["kind"] == "group":
        if not normalized["members"]:
            raise ValueError("Group cards need at least one member.")
        for member_id in normalized["members"]:
            if member_id == normalized["id"]:
                raise ValueError("A group cannot include itself.")
            member = index.get(member_id)
            if member is None:
                raise ValueError(f"Group member not found: {member_id}")
            if member.get("kind") == "group":
                raise ValueError(f"Nested groups are not allowed: {member_id}")
        return normalized
    if card_type in {"generic_pose", "generic_expression", "generic_perspective"}:
        if normalized["kind"] != "group" and not normalized.get("prompt"):
            raise ValueError("Prompt is empty.")
        return normalized
    if card_type not in {"pose"} | STYLE_PROMPT_CARD_TYPES and not normalized.get("prompt"):
        raise ValueError("Prompt is empty.")
    if card_type == "pose":
        if normalized["kind"] == "lora" and not normalized["lora"]:
            raise ValueError("LoRA pose cards need a lora value.")
        if normalized["kind"] == "openpose" and not normalized["openpose"]:
            raise ValueError("OpenPose cards need an openpose image path.")
        if normalized["kind"] == "prompt" and not normalized.get("prompt"):
            raise ValueError("Prompt is empty.")
        if normalized["override_perspective"]:
            visible = normalized["visible"]
            framing = normalized["framing"]
            if not (visible["front"] or visible["rear"] or any(framing.values())):
                raise ValueError(
                    "Poses that override perspective must set visible front/rear or framing flags."
                )
    if card_type == "perspective" and normalized["kind"] == "view":
        if normalized["zoom"] < 1:
            raise ValueError("Perspective zoom must be 1 or higher.")
    return normalized


def save_scene_card_yaml(
    card_type: str,
    relative_path: str,
    yaml_text: str,
    *,
    overwrite: bool = False,
) -> str:
    """Validate and write scene card YAML, preserving the pasted text after validation."""
    parsed = parse_scene_card_yaml(yaml_text)
    card_path = resolve_scene_card_path(card_type, relative_path, must_exist=False)
    stored_path = _posix_relative(card_path, get_scene_cards_dir(card_type)) if card_path.exists() else relative_path.replace("\\", "/")
    validate_scene_card(card_type, parsed, relative_path=stored_path)
    if card_path.exists() and not overwrite:
        raise FileExistsError(f"Card already exists: {relative_path}")
    card_path.parent.mkdir(parents=True, exist_ok=True)
    text = yaml_text if yaml_text.endswith("\n") else f"{yaml_text}\n"
    card_path.write_text(text, encoding="utf-8")
    return _posix_relative(card_path, get_scene_cards_dir(card_type))


def save_scene_card(
    card_type: str,
    relative_path: str,
    card: dict[str, Any],
    *,
    overwrite: bool = False,
) -> str:
    """Write a normalized scene card YAML file and return its relative path."""
    if not isinstance(card, dict):
        raise ValueError("Card data must be a mapping.")
    card_path = resolve_scene_card_path(card_type, relative_path, must_exist=False)
    stored_path = relative_path.replace("\\", "/")
    normalized = validate_scene_card(card_type, card, relative_path=stored_path)
    if card_path.exists() and not overwrite:
        raise FileExistsError(f"Card already exists: {relative_path}")
    card_path.parent.mkdir(parents=True, exist_ok=True)
    card_path.write_text(dump_scene_card(card_type, normalized), encoding="utf-8")
    return _posix_relative(card_path, get_scene_cards_dir(card_type))


def favorites_path(card_type: str) -> Path:
    """Return the favorites JSON path for a scene card type."""
    return PACK_ROOT / "data" / card_type_info(card_type)["favorites_file"]


def load_favorite_paths(card_type: str) -> set[str]:
    """Load favorite card paths from disk."""
    path = favorites_path(card_type)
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
    path = favorites_path(card_type)
    path.parent.mkdir(parents=True, exist_ok=True)
    ordered = sorted(paths, key=str.lower)
    path.write_text(json.dumps(ordered, indent=2) + "\n", encoding="utf-8")


def set_scene_card_favorite(card_type: str, relative_path: str, favorite: bool) -> bool:
    """Mark or unmark a scene card as favorite. Returns the stored favorite state."""
    card_path = resolve_scene_card_path(card_type, relative_path)
    stored = _posix_relative(card_path, get_scene_cards_dir(card_type))
    favorites = update_favorite_paths(
        load_favorite_paths(card_type),
        stored=stored,
        relative_path=relative_path,
        favorite=favorite,
    )
    save_favorite_paths(card_type, favorites)
    return path_is_favorite(stored, favorites)


def groups_using_scene_card(card_type: str, card_id: str) -> list[str]:
    """Return group card ids that list the given member id."""
    wanted = _as_text(card_id)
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
        members = [_as_text(member) for member in card.get("members") or []]
        if wanted in members:
            found.append(_as_text(card.get("id")) or Path(relative_path).stem)
    found.sort(key=str.lower)
    return found


def delete_scene_card(card_type: str, relative_path: str) -> dict[str, Any]:
    """Delete a scene card file and drop it from favorites."""
    card_path = resolve_scene_card_path(card_type, relative_path)
    stored = _posix_relative(card_path, get_scene_cards_dir(card_type))
    card_id = Path(stored).stem
    try:
        loaded = load_scene_card(card_type, stored)
        card_id = _as_text(loaded.get("id")) or card_id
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


def _make_load_node(card_type: str) -> type:
    """Create a Load * Card node class for one scene card type."""
    info = card_type_info(card_type)
    output_type = info["output_type"]
    emit_id = card_type in {"krea2_style_prompt", "minimax_h3_image_style_prompt"}

    class LoadSceneCard:
        """ComfyUI node that loads a YAML scene card into a dictionary."""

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

        RETURN_TYPES = (output_type, "STRING") if emit_id else (output_type,)
        RETURN_NAMES = ("card", "id") if emit_id else ("card",)
        FUNCTION = "load"
        CATEGORY = "ArtsyStages/Cards"

        def load(self, card: str) -> tuple[Any, ...]:
            loaded = load_scene_card(card_type, card)
            if emit_id:
                return (loaded, _as_text(loaded.get("id")) or Path(card).stem)
            return (loaded,)

        @classmethod
        def IS_CHANGED(cls, card: str) -> float:
            try:
                return resolve_scene_card_path(card_type, card).stat().st_mtime
            except (OSError, ValueError):
                return 0.0

        @classmethod
        def VALIDATE_INPUTS(cls, card: str) -> bool | str:
            try:
                resolve_scene_card_path(card_type, card)
            except (OSError, ValueError) as exc:
                return str(exc)
            return True

    LoadSceneCard.__name__ = info["node_class"]
    LoadSceneCard.__qualname__ = info["node_class"]
    return LoadSceneCard


def empty_style_prompt_card() -> dict[str, Any]:
    """Return an empty style prompt card."""
    return empty_scene_card("style_prompt")


def style_prompt_card_text(card: dict[str, Any] | None) -> str:
    """Return the prompt phrase stored on a style prompt card."""
    if not isinstance(card, dict):
        return ""
    return _as_text(card.get("prompt"))


def load_style_prompt_card_choice(value: str) -> dict[str, Any]:
    """Load a style prompt card, or return an empty card when no path is set."""
    if not _as_text(value):
        return empty_style_prompt_card()
    return load_scene_card("style_prompt", value)


def extra_card_text(card: dict[str, Any] | None) -> str:
    """Return the extra snippet stored on an extra card."""
    if not isinstance(card, dict):
        return ""
    return _as_text(card.get("prompt"))


LoadPerspectiveCard = _make_load_node("perspective")
LoadExpressionCard = _make_load_node("expression")
LoadPoseCard = _make_load_node("pose")
LoadBasePromptCard = _make_load_node("base_prompt")
LoadStylePromptCard = _make_load_node("style_prompt")
LoadKrea2BasePromptCard = _make_load_node("krea2_base_prompt")
LoadKrea2StylePromptCard = _make_load_node("krea2_style_prompt")
LoadMinimaxH3ImageBasePromptCard = _make_load_node("minimax_h3_image_base_prompt")
LoadMinimaxH3ImageStylePromptCard = _make_load_node("minimax_h3_image_style_prompt")
LoadGenericPerspectiveCard = _make_load_node("generic_perspective")
LoadGenericExpressionCard = _make_load_node("generic_expression")
LoadGenericPoseCard = _make_load_node("generic_pose")

NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_LoadPerspectiveCard": LoadPerspectiveCard,
    "ArtsyStages_LoadExpressionCard": LoadExpressionCard,
    "ArtsyStages_LoadPoseCard": LoadPoseCard,
    "ArtsyStages_LoadBasePromptCard": LoadBasePromptCard,
    "ArtsyStages_LoadStylePromptCard": LoadStylePromptCard,
    "ArtsyStages_LoadKrea2BasePromptCard": LoadKrea2BasePromptCard,
    "ArtsyStages_LoadKrea2StylePromptCard": LoadKrea2StylePromptCard,
    "ArtsyStages_LoadMinimaxH3ImageBasePromptCard": LoadMinimaxH3ImageBasePromptCard,
    "ArtsyStages_LoadMinimaxH3ImageStylePromptCard": LoadMinimaxH3ImageStylePromptCard,
    "ArtsyStages_LoadGenericPerspectiveCard": LoadGenericPerspectiveCard,
    "ArtsyStages_LoadGenericExpressionCard": LoadGenericExpressionCard,
    "ArtsyStages_LoadGenericPoseCard": LoadGenericPoseCard,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_LoadPerspectiveCard": "Load Perspective Card",
    "ArtsyStages_LoadExpressionCard": "Load Expression Card",
    "ArtsyStages_LoadPoseCard": "Load Pose Card",
    "ArtsyStages_LoadBasePromptCard": "Load Base Prompt Card",
    "ArtsyStages_LoadStylePromptCard": "Load Style Prompt Card",
    "ArtsyStages_LoadKrea2BasePromptCard": "Load Krea 2 Base Prompt Card",
    "ArtsyStages_LoadKrea2StylePromptCard": "Load Krea 2 Style Prompt Card",
    "ArtsyStages_LoadMinimaxH3ImageBasePromptCard": "Load MiniMax H3 Image Base Prompt Card",
    "ArtsyStages_LoadMinimaxH3ImageStylePromptCard": "Load MiniMax H3 Image Style Prompt Card",
    "ArtsyStages_LoadGenericPerspectiveCard": "Load Generic Perspective Card",
    "ArtsyStages_LoadGenericExpressionCard": "Load Generic Expression Card",
    "ArtsyStages_LoadGenericPoseCard": "Load Generic Pose Card",
}
