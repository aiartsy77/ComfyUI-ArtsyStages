"""Load, normalize, validate, and save scene card YAML."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import yaml

from .constants import (
    BASE_PROMPT_CARD_TYPES,
    CARD_EXTENSIONS,
    FACING_VALUES,
    FRAMING_TEMPLATE,
    PERSPECTIVE_VIEW_TEMPLATE,
    PROMPT_ONLY_CARD_TYPES,
    STYLE_PROMPT_CARD_TYPES,
    VISIBLE_TEMPLATE,
)
from .paths import (
    list_scene_card_files,
    resolve_scene_card_path,
    sanitize_card_id,
)
from .registry import (
    card_type_info,
    empty_scene_card,
    get_scene_cards_dir,
    scene_card_template_path,
)
from .util import as_bool, as_int, as_str_list, as_text, mapping, posix_relative

def read_yaml_mapping(card_path: Path) -> dict[str, Any]:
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


def normalize_visible(value: Any, defaults: dict[str, bool]) -> dict[str, bool]:
    """Fill visible.front/rear flags."""
    loaded = mapping(value)
    return {
        "front": as_bool(loaded.get("front"), defaults["front"]),
        "rear": as_bool(loaded.get("rear"), defaults["rear"]),
    }


def normalize_framing(value: Any, defaults: dict[str, bool]) -> dict[str, bool]:
    """Fill framing flags."""
    loaded = mapping(value)
    return {key: as_bool(loaded.get(key), defaults[key]) for key in FRAMING_TEMPLATE}


def infer_kind(card_type: str, loaded: dict[str, Any]) -> str:
    """Infer a card kind from explicit data or obvious fields."""
    info = card_type_info(card_type)
    kind = as_text(loaded.get("kind")).lower()
    if kind in info["kinds"]:
        return kind
    if as_str_list(loaded.get("members")):
        return "group"
    if card_type in BASE_PROMPT_CARD_TYPES:
        target = as_text(loaded.get("target") or loaded.get("kind")).lower()
        return target if target in info["kinds"] else info["default_kind"]
    if card_type in {"generic_pose", "generic_expression", "generic_perspective"}:
        return kind if kind in info["kinds"] else info["default_kind"]
    if card_type == "pose":
        if as_text(loaded.get("openpose") or loaded.get("openpose_path")):
            return "openpose"
        if as_text(loaded.get("lora")) or "<lora:" in as_text(loaded.get("prompt")).lower():
            return "lora"
        return "prompt"
    return info["default_kind"]


def normalize_scene_card(card_type: str, loaded: dict[str, Any], *, fallback_id: str = "") -> dict[str, Any]:
    """Fill defaults and coerce a loaded mapping into a complete scene card."""
    source = loaded if isinstance(loaded, dict) else {}
    kind = infer_kind(card_type, source)
    card = empty_scene_card(card_type, kind)
    card_id = as_text(source.get("id")) or fallback_id
    card["id"] = card_id
    card["name"] = as_text(source.get("name")) or card_id
    card["kind"] = kind
    card["tags"] = as_str_list(source.get("tags"))
    card["notes"] = as_text(source.get("notes"))
    if kind == "group":
        card["members"] = as_str_list(source.get("members"))
        return card
    card["prompt"] = as_text(source.get("prompt"))
    if card_type in BASE_PROMPT_CARD_TYPES:
        if card_type == "base_prompt":
            card["upscale_backend"] = as_text(source.get("upscale_backend"))
        return card
    if card_type in {"generic_pose", "generic_expression", "generic_perspective"}:
        return card
    if card_type == "perspective":
        facing = as_text(source.get("facing")).lower() or "front"
        card["facing"] = facing if facing in FACING_VALUES else "front"
        card["zoom"] = as_int(source.get("zoom"), 4)
        card["visible"] = normalize_visible(source.get("visible"), PERSPECTIVE_VIEW_TEMPLATE["visible"])
        card["framing"] = normalize_framing(source.get("framing"), PERSPECTIVE_VIEW_TEMPLATE["framing"])
        return card
    if card_type in PROMPT_ONLY_CARD_TYPES:
        return card
    card["lora"] = as_text(source.get("lora"))
    card["trigger"] = as_text(source.get("trigger"))
    card["openpose"] = as_text(source.get("openpose") or source.get("openpose_path"))
    card["override_perspective"] = as_bool(source.get("override_perspective"), False)
    card["zoom"] = as_int(source.get("zoom"), 0)
    card["visible"] = normalize_visible(source.get("visible"), VISIBLE_TEMPLATE)
    card["framing"] = normalize_framing(source.get("framing"), FRAMING_TEMPLATE)
    return card


def yaml_scalar(value: Any) -> str:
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


def yaml_block(value: str) -> str:
    """Dump multiline text as a literal block, or a quoted scalar if single-line."""
    text = (value or "").replace("\r\n", "\n")
    if "\n" not in text:
        return yaml_scalar(text)
    indented = "\n".join(("  " + line) if line else "" for line in text.split("\n"))
    return "|\n" + indented


def yaml_list(name: str, items: list[str], indent: int = 0) -> list[str]:
    """Dump a string list, using [] when empty."""
    pad = " " * indent
    if not items:
        return [f"{pad}{name}: []"]
    lines = [f"{pad}{name}:"]
    for item in items:
        lines.append(f"{pad}  - {yaml_scalar(item)}")
    return lines


def dump_scene_card(card_type: str, card: dict[str, Any]) -> str:
    """Serialize a scene card in the pack template layout."""
    normalized = normalize_scene_card(card_type, card, fallback_id=as_text(card.get("id")))
    lines = [
        f"id: {yaml_scalar(normalized['id'])}",
        f"name: {yaml_scalar(normalized['name'])}",
        f"kind: {yaml_scalar(normalized['kind'])}",
    ]
    if normalized["kind"] == "group":
        lines.extend(yaml_list("members", normalized.get("members") or []))
        lines.extend(yaml_list("tags", normalized.get("tags") or []))
        lines.append(f"notes: {yaml_scalar(normalized['notes'])}")
        return "\n".join(lines) + "\n"
    if card_type in BASE_PROMPT_CARD_TYPES:
        lines.append(f"prompt: {yaml_block(normalized['prompt'])}")
        lines.extend(yaml_list("tags", normalized.get("tags") or []))
        lines.append(f"notes: {yaml_scalar(normalized['notes'])}")
        return "\n".join(lines) + "\n"
    if card_type == "extra":
        lines.append(f"prompt: {yaml_block(normalized['prompt'])}")
        lines.extend(yaml_list("tags", normalized.get("tags") or []))
        lines.append(f"notes: {yaml_scalar(normalized['notes'])}")
        return "\n".join(lines) + "\n"
    if card_type in {"generic_pose", "generic_expression", "generic_perspective"}:
        lines.append(f"prompt: {yaml_block(normalized['prompt'])}")
        lines.extend(yaml_list("tags", normalized.get("tags") or []))
        lines.append(f"notes: {yaml_scalar(normalized['notes'])}")
        return "\n".join(lines) + "\n"
    lines.append(f"prompt: {yaml_scalar(normalized['prompt'])}")
    if card_type == "perspective":
        lines.extend(
            [
                f"zoom: {int(normalized['zoom'])}",
                f"facing: {yaml_scalar(normalized['facing'])}",
                "visible:",
                f"  front: {yaml_scalar(normalized['visible']['front'])}",
                f"  rear: {yaml_scalar(normalized['visible']['rear'])}",
                "framing:",
            ]
        )
        for key, flag in normalized["framing"].items():
            lines.append(f"  {key}: {yaml_scalar(flag)}")
    elif card_type == "pose":
        lines.extend(
            [
                f"lora: {yaml_scalar(normalized['lora'])}",
                f"trigger: {yaml_scalar(normalized['trigger'])}",
                f"openpose: {yaml_scalar(normalized['openpose'])}",
                f"override_perspective: {yaml_scalar(normalized['override_perspective'])}",
                f"zoom: {int(normalized['zoom'])}",
                "visible:",
                f"  front: {yaml_scalar(normalized['visible']['front'])}",
                f"  rear: {yaml_scalar(normalized['visible']['rear'])}",
                "framing:",
            ]
        )
        for key, flag in normalized["framing"].items():
            lines.append(f"  {key}: {yaml_scalar(flag)}")
    lines.extend(yaml_list("tags", normalized.get("tags") or []))
    lines.append(f"notes: {yaml_scalar(normalized['notes'])}")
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
    loaded = read_yaml_mapping(card_path)
    return normalize_scene_card(card_type, loaded, fallback_id=card_path.stem)


def load_upscale_prompt_card(filename: str | Path) -> dict[str, Any]:
    """Load a non-Illustrious upscale prompt card from cards/upscale."""
    from ...shared.config import resolve_upscale_prompt_card_path

    card_path = resolve_upscale_prompt_card_path(filename)
    loaded = read_yaml_mapping(card_path)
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
        card_id = as_text(card.get("id"))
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
    wanted = as_text(card_id)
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
            existing_id = as_text(existing.get("id"))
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
    stored_path = posix_relative(card_path, get_scene_cards_dir(card_type)) if card_path.exists() else relative_path.replace("\\", "/")
    validate_scene_card(card_type, parsed, relative_path=stored_path)
    if card_path.exists() and not overwrite:
        raise FileExistsError(f"Card already exists: {relative_path}")
    card_path.parent.mkdir(parents=True, exist_ok=True)
    text = yaml_text if yaml_text.endswith("\n") else f"{yaml_text}\n"
    card_path.write_text(text, encoding="utf-8")
    return posix_relative(card_path, get_scene_cards_dir(card_type))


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
    return posix_relative(card_path, get_scene_cards_dir(card_type))
