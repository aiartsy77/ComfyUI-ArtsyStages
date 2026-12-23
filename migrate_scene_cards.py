"""Migrate old PeerNodes pose, expression, and perspective catalogs into scene cards."""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import Any

import yaml

from nodes.artsy_stages.scene_cards import dump_scene_card, empty_scene_card, normalize_scene_card

PACK_ROOT = Path(__file__).resolve().parent
DEFAULT_SOURCE = Path(
    r"D:\ai\ComfyUI_windows_portable\ComfyUI\custom_nodes\ComfyUI-peernodes\presets"
)
DEFAULT_DEST = PACK_ROOT / "cards"
LORA_RE = re.compile(r"<lora:[^>]+>", re.IGNORECASE)

POSE_TAG_TOKENS = {
    "STANDING": "standing",
    "SITTING": "sitting",
    "KNEELING": "kneeling",
    "LYING": "lying",
    "WALKING": "walking",
    "RUNNING": "running",
    "LEANING": "leaning_forward",
    "BENT": "bent_over",
    "ALL_FOURS": "all_fours",
}


def _as_text(value: Any) -> str:
    """Coerce a YAML scalar to a stripped string."""
    if value is None:
        return ""
    return str(value).strip()


def _as_int(value: Any, default: int = 0) -> int:
    """Coerce a YAML scalar to int."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def load_catalog(path: Path) -> dict[str, Any]:
    """Load an old entries/groups catalog."""
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Catalog must be a mapping: {path}")
    return data


def infer_pose_tags(card_id: str) -> list[str]:
    """Infer a few obvious pose tags from the old key name."""
    tags: list[str] = []
    upper = card_id.upper()
    for token, tag in POSE_TAG_TOKENS.items():
        if token in upper and tag not in tags:
            tags.append(tag)
    return tags


def infer_perspective_facts(card_id: str, zoom: int) -> dict[str, Any]:
    """Infer facing, visibility, and framing from the old perspective key and zoom."""
    upper = card_id.upper()
    facing = "front"
    visible = {"front": True, "rear": False}
    if any(word in upper for word in ("REAR", "BEHIND")):
        facing = "rear"
        visible = {"front": False, "rear": True}
    elif "SIDE" in upper:
        facing = "side"
        visible = {"front": False, "rear": False}
    elif "ANGLE" in upper:
        facing = "three_quarter"
        visible = {"front": True, "rear": True}
    framing = {
        "face": zoom <= 3 or "PORTRAIT" in upper or "CLOSE" in upper,
        "torso": zoom >= 2,
        "hips": zoom >= 3,
        "thighs": zoom >= 4 or "FULL" in upper or "COWBOY" in upper,
        "legs": zoom >= 5 or "FULL" in upper,
        "full_body": zoom >= 5 or "FULL" in upper,
    }
    if "PORTRAIT" in upper:
        framing = {
            "face": True,
            "torso": False,
            "hips": False,
            "thighs": False,
            "legs": False,
            "full_body": False,
        }
    return {
        "facing": facing,
        "visible": visible,
        "framing": framing,
        "tags": ["needs_review"],
    }


def extract_lora(prompt: str) -> tuple[str, str]:
    """Split a leading or embedded LoRA tag out of a prompt."""
    match = LORA_RE.search(prompt or "")
    if not match:
        return "", prompt
    lora = match.group(0).strip()
    remainder = (prompt[: match.start()] + prompt[match.end() :]).strip(" ,")
    return lora, remainder


def migrate_expression_entry(card_id: str, value: Any) -> dict[str, Any]:
    """Convert one old expression entry into a card."""
    card = empty_scene_card("expression", "prompt")
    card["id"] = card_id
    card["name"] = card_id.replace("_", " ").title()
    if isinstance(value, dict):
        card["prompt"] = _as_text(value.get("prompt") or value.get("text"))
    else:
        card["prompt"] = _as_text(value)
    return card


def migrate_perspective_entry(card_id: str, value: Any) -> dict[str, Any]:
    """Convert one old perspective entry into a card."""
    card = empty_scene_card("perspective", "view")
    card["id"] = card_id
    card["name"] = card_id.replace("_", " ").title()
    if isinstance(value, dict):
        card["prompt"] = _as_text(value.get("prompt"))
        card["zoom"] = _as_int(value.get("zoom"), 4)
    else:
        card["prompt"] = _as_text(value)
    facts = infer_perspective_facts(card_id, int(card["zoom"]))
    card.update(facts)
    return card


def migrate_pose_entry(card_id: str, value: Any) -> tuple[dict[str, Any], str]:
    """Convert one old pose entry into a card and destination subfolder."""
    source = value if isinstance(value, dict) else {"prompt": value}
    prompt = _as_text(source.get("prompt"))
    openpose = _as_text(source.get("openpose_path") or source.get("openpose"))
    lora, prompt_without_lora = extract_lora(prompt)
    if not lora:
        lora = _as_text(source.get("lora"))
    if openpose:
        kind = "openpose"
        folder = "openpose"
        first = Path(openpose.replace("\\", "/")).parts[0] if Path(openpose).parts else ""
        if first and first not in {".", ".."}:
            folder = f"openpose/{first}"
    elif lora:
        kind = "lora"
        folder = "lora"
        prompt = prompt_without_lora
    else:
        kind = "prompt"
        folder = ""
        if not prompt:
            prompt = card_id
    card = empty_scene_card("pose", kind)
    card["id"] = card_id
    card["name"] = card_id.replace("_", " ").title()
    card["kind"] = kind
    card["prompt"] = prompt
    card["lora"] = lora
    card["openpose"] = openpose
    card["override_perspective"] = bool(source.get("override_perspective", False))
    card["zoom"] = _as_int(source.get("zoom"), 0)
    card["tags"] = infer_pose_tags(card_id)
    if card["override_perspective"]:
        facts = infer_perspective_facts(f"{card_id} {prompt}", card["zoom"] or 5)
        card["visible"] = facts["visible"]
        card["framing"] = facts["framing"]
        if "needs_review" not in card["tags"]:
            card["tags"].append("needs_review")
    return card, folder


def migrate_group(card_type: str, card_id: str, members: Any, known_ids: set[str]) -> dict[str, Any]:
    """Convert one old group into a group card, dropping missing members."""
    card = empty_scene_card(card_type, "group")
    card["id"] = card_id
    card["name"] = card_id.replace("_", " ").title()
    kept: list[str] = []
    if isinstance(members, list):
        for member in members:
            member_id = _as_text(member)
            if member_id and member_id in known_ids and member_id not in kept:
                kept.append(member_id)
    card["members"] = kept
    return card


def write_card(dest_root: Path, folder: str, card_type: str, card: dict[str, Any], *, dry_run: bool) -> Path:
    """Write one migrated card."""
    normalized = normalize_scene_card(card_type, card, fallback_id=card["id"])
    filename = f"{normalized['id']}.yaml"
    dest = dest_root / folder / filename if folder else dest_root / filename
    if not dry_run:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(dump_scene_card(card_type, normalized), encoding="utf-8")
    return dest


def migrate_type(
    card_type: str,
    catalog_path: Path,
    dest_root: Path,
    *,
    dry_run: bool = False,
) -> tuple[int, list[str]]:
    """Migrate one catalog into individual cards."""
    catalog = load_catalog(catalog_path)
    entries = catalog.get("entries") if isinstance(catalog.get("entries"), dict) else {}
    groups = catalog.get("groups") if isinstance(catalog.get("groups"), dict) else {}
    written = 0
    warnings: list[str] = []
    known_ids = set(entries)
    seen_keys: dict[str, int] = {}
    for line in catalog_path.read_text(encoding="utf-8").splitlines():
        if line.startswith("  ") and not line.startswith("    ") and line.strip().endswith(":"):
            key = line.strip()[:-1]
            seen_keys[key] = seen_keys.get(key, 0) + 1
    for key, count in seen_keys.items():
        if count > 1 and key in {"entries", "groups"}:
            continue
        if count > 1:
            warnings.append(f"{card_type} {key}: duplicate catalog key, last entry kept")
    for card_id, value in entries.items():
        folder = ""
        if card_type == "expression":
            card = migrate_expression_entry(str(card_id), value)
        elif card_type == "perspective":
            card = migrate_perspective_entry(str(card_id), value)
        else:
            card, folder = migrate_pose_entry(str(card_id), value)
        if not card.get("prompt") and card_type != "pose":
            warnings.append(f"{card_type} {card_id}: empty prompt")
        write_card(dest_root, folder, card_type, card, dry_run=dry_run)
        written += 1
    for card_id, members in groups.items():
        card = migrate_group(card_type, str(card_id), members, known_ids)
        if not card["members"]:
            warnings.append(f"{card_type} group {card_id}: no valid members")
            continue
        write_card(dest_root, "groups", card_type, card, dry_run=dry_run)
        written += 1
    return written, warnings


def parse_args() -> argparse.Namespace:
    """Parse command-line options."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--dest", type=Path, default=DEFAULT_DEST)
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def main() -> int:
    """Migrate perspectives, expressions, and poses."""
    args = parse_args()
    mapping = {
        "perspective": (args.source / "perspectives.yaml", args.dest / "perspectives"),
        "expression": (args.source / "expressions.yaml", args.dest / "expressions"),
        "pose": (args.source / "poses.yaml", args.dest / "poses"),
    }
    total = 0
    warnings: list[str] = []
    for card_type, (source, dest) in mapping.items():
        if not source.is_file():
            raise FileNotFoundError(f"Catalog not found: {source}")
        converted, type_warnings = migrate_type(card_type, source, dest, dry_run=args.dry_run)
        action = "Would migrate" if args.dry_run else "Migrated"
        print(f"{action} {converted} {card_type} cards to {dest}")
        total += converted
        warnings.extend(type_warnings)
    print(f"{'Would migrate' if args.dry_run else 'Migrated'} {total} scene cards")
    if warnings:
        print(f"{len(warnings)} warning(s):")
        for message in warnings:
            print(f"  {message}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
