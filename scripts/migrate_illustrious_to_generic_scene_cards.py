"""One-shot migration: Illustrious scene cards → generic natural-language cards.

Skips LoRA and OpenPose pose entries. Rewrites prompt fields via scene_nl_convert.
"""

from __future__ import annotations

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from nodes.artsy_stages.generic.scene_cards import dump_scene_card, normalize_scene_card
from nodes.artsy_stages.shared.scene_nl_convert import danbooru_tags_to_natural

ILLUSTRIOUS = ROOT / "cards" / "illustrious"
GENERIC = ROOT / "cards" / "generic"

TYPE_MAP = {
    "poses": ("pose", "generic_pose"),
    "perspectives": ("perspective", "generic_perspective"),
    "expressions": ("expression", "generic_expression"),
}

ROLE_MAP = {
    "generic_pose": "pose",
    "generic_perspective": "perspective",
    "generic_expression": "expression",
}


def _should_skip_pose(rel: str, data: dict) -> bool:
    rel_lower = rel.lower().replace("\\", "/")
    kind = str(data.get("kind") or "").lower()
    if kind in {"lora", "openpose"}:
        return True
    if rel_lower.startswith("lora/") or "/lora/" in rel_lower:
        return True
    if rel_lower.startswith("openpose/") or "/openpose/" in rel_lower:
        return True
    if kind != "group" and not str(data.get("prompt") or "").strip():
        return True
    return False


def migrate_folder(folder: str, illu_type: str, generic_type: str) -> dict[str, str]:
    """Migrate one card family; return id → relative path for group member filtering."""
    source = ILLUSTRIOUS / folder
    dest = GENERIC / folder
    dest.mkdir(parents=True, exist_ok=True)
    role = ROLE_MAP[generic_type]
    id_index: dict[str, str] = {}
    for path in sorted(source.rglob("*.yaml")):
        rel = path.relative_to(source).as_posix()
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if not isinstance(data, dict):
            continue
        if folder == "poses" and _should_skip_pose(rel, data):
            continue
        kind = str(data.get("kind") or "").lower()
        card_id = str(data.get("id") or path.stem)
        if kind == "group":
            members = [str(m).strip() for m in data.get("members") or [] if str(m).strip()]
            data["members"] = members
        elif str(data.get("prompt") or "").strip():
            data["prompt"] = danbooru_tags_to_natural(str(data["prompt"]), role)
        payload = {
            "id": card_id,
            "name": str(data.get("name") or card_id),
            "kind": kind or ("view" if generic_type == "generic_perspective" else "prompt"),
            "tags": list(data.get("tags") or []),
            "notes": str(data.get("notes") or ""),
        }
        if kind == "group":
            payload["members"] = list(data.get("members") or [])
        else:
            payload["prompt"] = str(data.get("prompt") or "")
        normalized = normalize_scene_card(generic_type, payload, fallback_id=card_id)
        out_path = dest / rel
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(dump_scene_card(generic_type, normalized), encoding="utf-8")
        id_index[card_id] = rel
    return id_index


def filter_group_members(folder: str, generic_type: str, id_index: dict[str, str]) -> None:
    """Drop group members that were not migrated."""
    dest = GENERIC / folder
    for path in dest.rglob("*.yaml"):
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if str(data.get("kind") or "").lower() != "group":
            continue
        members = [m for m in (data.get("members") or []) if m in id_index]
        if not members:
            path.unlink(missing_ok=True)
            continue
        data["members"] = members
        normalized = normalize_scene_card(generic_type, data, fallback_id=path.stem)
        path.write_text(dump_scene_card(generic_type, normalized), encoding="utf-8")


def main() -> None:
    for folder, (_illu, generic_type) in TYPE_MAP.items():
        index = migrate_folder(folder, _illu, generic_type)
        filter_group_members(folder, generic_type, index)
        print(f"{folder}: wrote {len(index)} cards under {GENERIC / folder}")


if __name__ == "__main__":
    main()