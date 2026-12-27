"""Migrate old PeerNodes archetype cards into the ArtsyStages archetype card format."""

from __future__ import annotations

import argparse
from pathlib import Path

import yaml

from nodes.artsy_stages.archetype_cards import normalize_legacy_archetype

PACK_ROOT = Path(__file__).resolve().parent
DEFAULT_SOURCE = Path(
    r"D:\ai\ComfyUI_windows_portable\ComfyUI\custom_nodes\ComfyUI-peernodes\cards_archetypes"
)
DEFAULT_DEST = PACK_ROOT / "cards" / "archetypes"
CARD_EXTENSIONS = {".yaml", ".yml"}


def _yaml_scalar(value: str) -> str:
    dumped = yaml.safe_dump(
        value,
        default_style='"',
        allow_unicode=True,
        width=1000,
    ).strip()
    return dumped


def dump_card(card: dict) -> str:
    """Serialize a migrated archetype card in the pack template layout."""
    locations = card["locations"]["list"] or [""]
    location_lines = "\n".join(f"    - {_yaml_scalar(item)}" for item in locations)
    return "\n".join(
        [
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
    files = [
        path
        for path in source.rglob("*")
        if path.is_file() and path.suffix.lower() in CARD_EXTENSIONS
    ]
    files.sort(key=lambda path: str(path).lower())
    return files


def migrate_all(source: Path, dest: Path, *, dry_run: bool = False) -> tuple[int, list[str]]:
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
            card = normalize_legacy_archetype(loaded)
            text = dump_card(card)
            if not dry_run:
                dest_path.parent.mkdir(parents=True, exist_ok=True)
                dest_path.write_text(text, encoding="utf-8")
            converted += 1
        except (OSError, ValueError, yaml.YAMLError) as exc:
            errors.append(f"{relative.as_posix()}: {exc}")
    return converted, errors


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--dest", type=Path, default=DEFAULT_DEST)
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    converted, errors = migrate_all(args.source, args.dest, dry_run=args.dry_run)
    action = "Would migrate" if args.dry_run else "Migrated"
    print(f"{action} {converted} archetype cards to {args.dest}")
    if errors:
        print(f"{len(errors)} file(s) failed:")
        for message in errors:
            print(f"  {message}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())