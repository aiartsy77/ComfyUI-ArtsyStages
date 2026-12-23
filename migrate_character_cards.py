"""Migrate old Peernodes character cards into the ArtsyStages card format."""

from __future__ import annotations

import argparse
import copy
from pathlib import Path
from typing import Any

import yaml

PACK_ROOT = Path(__file__).resolve().parent
DEFAULT_SOURCE = Path(
    r"D:\ai\ComfyUI_windows_portable\ComfyUI\custom_nodes\ComfyUI-peernodes\cards_characters"
)
DEFAULT_DEST = PACK_ROOT / "cards" / "characters"
CARD_EXTENSIONS = {".yaml", ".yml"}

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


def _as_text(value: Any) -> str:
    """Coerce a YAML scalar to a stripped string."""
    if value is None:
        return ""
    return str(value).strip()


def _mapping(value: Any) -> dict[str, Any]:
    """Return a dict or an empty mapping."""
    return value if isinstance(value, dict) else {}


def split_eyes_and_skin(eyes_value: Any) -> tuple[str, str]:
    """Keep comma-separated entries that end with 'eyes'; move the rest to skin."""
    parts = [part.strip() for part in _as_text(eyes_value).split(",") if part.strip()]
    eyes = [part for part in parts if part.lower().endswith("eyes")]
    skin = [part for part in parts if not part.lower().endswith("eyes")]
    return ", ".join(eyes), ", ".join(skin)


def migrate_locations(value: Any) -> dict[str, Any]:
    """Convert a flat location list into the new locations mapping."""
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


def migrate_card(old: dict[str, Any]) -> dict[str, Any]:
    """Map one old character card onto the new template."""
    card = copy.deepcopy(CHARACTER_CARD_TEMPLATE)
    traits = _mapping(old.get("traits"))
    clothing = _mapping(old.get("clothing"))
    outfit_override = _mapping(old.get("outfit_override"))
    specs = _mapping(old.get("specs"))
    eyes, skin = split_eyes_and_skin(traits.get("eyes"))
    card["id"] = _as_text(old.get("id"))
    card["name"] = _as_text(old.get("name"))
    card["lora"] = _as_text(old.get("lora"))
    card["trigger"] = _as_text(old.get("trigger"))
    card["prefix"] = _as_text(old.get("prefix"))
    card["traits"]["eyes"] = eyes
    card["traits"]["hair"] = _as_text(traits.get("hair"))
    card["traits"]["skin"] = skin
    card["body"]["front"] = _as_text(specs.get("breasts"))
    card["clothing"]["upper_body"] = _as_text(clothing.get("upper_body"))
    card["clothing"]["lower_body"] = _as_text(clothing.get("lower_body"))
    card["clothing"]["footwear"] = _as_text(clothing.get("footwear"))
    card["clothing"]["extra_front"] = _as_text(clothing.get("extra_front"))
    card["clothing"]["extra_rear"] = _as_text(clothing.get("extra_rear"))
    card["clothing"]["lora"] = _as_text(clothing.get("lora") or outfit_override.get("lora"))
    extra = _as_text(old.get("extra"))
    outfit_prompt = _as_text(outfit_override.get("prompt"))
    if outfit_prompt and outfit_prompt.lower() not in extra.lower():
        extra = ", ".join(part for part in (extra, outfit_prompt) if part)
    card["extra"] = extra
    card["extra_negative"] = _as_text(old.get("extra_negative"))
    card["locations"] = migrate_locations(old.get("locations"))
    return card


def _yaml_scalar(value: str) -> str:
    """Dump a string scalar with stable quoting."""
    dumped = yaml.safe_dump(
        value,
        default_style='"',
        allow_unicode=True,
        width=1000,
    ).strip()
    return dumped


def dump_card(card: dict[str, Any]) -> str:
    """Serialize a migrated card in the ArtsyStages template layout."""
    locations = card["locations"]["list"] or [""]
    location_lines = "\n".join(f"    - {_yaml_scalar(item)}" for item in locations)
    return "\n".join(
        [
            f"id: {_yaml_scalar(card['id'])}",
            f"name: {_yaml_scalar(card['name'])}",
            f"lora: {_yaml_scalar(card['lora'])}",
            f"trigger: {_yaml_scalar(card['trigger'])}",
            f"prefix: {_yaml_scalar(card['prefix'])}",
            "",
            "traits:",
            f"  eyes: {_yaml_scalar(card['traits']['eyes'])}",
            f"  hair: {_yaml_scalar(card['traits']['hair'])}",
            f"  skin: {_yaml_scalar(card['traits']['skin'])}",
            "",
            "body:",
            f"  description: {_yaml_scalar(card['body']['description'])}",
            f"  front: {_yaml_scalar(card['body']['front'])}",
            f"  rear: {_yaml_scalar(card['body']['rear'])}",
            "",
            "clothing:",
            f"  upper_body: {_yaml_scalar(card['clothing']['upper_body'])}",
            f"  lower_body: {_yaml_scalar(card['clothing']['lower_body'])}",
            f"  footwear: {_yaml_scalar(card['clothing']['footwear'])}",
            f"  extra_front: {_yaml_scalar(card['clothing']['extra_front'])}",
            f"  extra_rear: {_yaml_scalar(card['clothing']['extra_rear'])}",
            f"  lora: {_yaml_scalar(card['clothing']['lora'])}",
            "",
            f"accessories: {_yaml_scalar(card['accessories'])}",
            "",
            f"extra: {_yaml_scalar(card['extra'])}",
            f"extra_negative: {_yaml_scalar(card['extra_negative'])}",
            "",
            "locations:",
            f"  default_lora: {_yaml_scalar(card['locations']['default_lora'])}",
            "  list:",
            location_lines,
            "",
        ]
    )


def iter_source_cards(source: Path) -> list[Path]:
    """Return YAML card files under the source directory, including subfolders."""
    files = [
        path
        for path in source.rglob("*")
        if path.is_file() and path.suffix.lower() in CARD_EXTENSIONS
    ]
    files.sort(key=lambda path: str(path).lower())
    return files


def migrate_all(source: Path, dest: Path, *, dry_run: bool = False) -> tuple[int, list[str]]:
    """Migrate every source card into dest, preserving relative folders."""
    if not source.is_dir():
        raise FileNotFoundError(f"Source folder not found: {source}")
    converted = 0
    errors: list[str] = []
    for src_path in iter_source_cards(source):
        relative = src_path.relative_to(source)
        dest_path = dest / relative
        try:
            loaded = yaml.safe_load(src_path.read_text(encoding="utf-8"))
            if loaded is None:
                loaded = {}
            if not isinstance(loaded, dict):
                raise ValueError("card is not a YAML mapping")
            text = dump_card(migrate_card(loaded))
            if not dry_run:
                dest_path.parent.mkdir(parents=True, exist_ok=True)
                dest_path.write_text(text, encoding="utf-8")
            converted += 1
        except (OSError, ValueError, yaml.YAMLError) as exc:
            errors.append(f"{relative.as_posix()}: {exc}")
    return converted, errors


def parse_args() -> argparse.Namespace:
    """Parse command-line options."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--dest", type=Path, default=DEFAULT_DEST)
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def main() -> int:
    """Run the migration and print a short summary."""
    args = parse_args()
    converted, errors = migrate_all(args.source, args.dest, dry_run=args.dry_run)
    action = "Would migrate" if args.dry_run else "Migrated"
    print(f"{action} {converted} character cards to {args.dest}")
    if errors:
        print(f"{len(errors)} file(s) failed:")
        for message in errors:
            print(f"  {message}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
