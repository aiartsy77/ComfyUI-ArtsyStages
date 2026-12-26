"""Migrate PeerNodes location YAML files into ArtsyStages location cards."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import yaml

from nodes.artsy_stages.location_cards import dump_location_card, normalize_location_card

PACK_ROOT = Path(__file__).resolve().parent
DEFAULT_SOURCE = Path(
    r"D:\ai\ComfyUI_windows_portable\ComfyUI\custom_nodes\ComfyUI-peernodes\cards_locations"
)
DEFAULT_DEST = PACK_ROOT / "cards" / "locations"
CARD_EXTENSIONS = {".yaml", ".yml"}


def _as_text(value: Any) -> str:
    """Coerce a YAML scalar to a stripped string."""
    if value is None:
        return ""
    return str(value).strip()


def display_name(stem: str) -> str:
    """Turn a filename stem into a readable card name."""
    text = stem.replace("_", " ").replace("-", " ").strip()
    parts = []
    for part in text.split():
        parts.append(part[:1].upper() + part[1:] if part else part)
    return " ".join(parts) or stem


def iter_yaml_files(source: Path) -> list[Path]:
    """Return YAML files under a source directory, including subfolders."""
    files = [
        path
        for path in source.rglob("*")
        if path.is_file() and path.suffix.lower() in CARD_EXTENSIONS
    ]
    files.sort(key=lambda path: str(path).lower())
    return files


def migrate_location_card(old: dict[str, Any], *, relative: Path) -> dict[str, Any]:
    """Map one PeerNodes location file onto the location card template."""
    card = normalize_location_card(old, fallback_id=relative.stem)
    if not _as_text(old.get("id")):
        card["id"] = relative.stem
    if not _as_text(old.get("name")):
        card["name"] = display_name(relative.stem)
    folder = relative.parent.as_posix()
    if folder not in {"", "."} and folder not in card["tags"]:
        card["tags"] = [folder, *card["tags"]]
    return card


def migrate_locations(source: Path, dest: Path, *, dry_run: bool = False) -> tuple[int, list[str]]:
    """Migrate every location YAML file into dest, preserving relative folders."""
    if not source.is_dir():
        raise FileNotFoundError(f"Location folder not found: {source}")
    converted = 0
    errors: list[str] = []
    for src_path in iter_yaml_files(source):
        relative = src_path.relative_to(source)
        dest_path = dest / relative
        try:
            loaded = yaml.safe_load(src_path.read_text(encoding="utf-8"))
            if loaded is None:
                loaded = {}
            if not isinstance(loaded, dict):
                raise ValueError("card is not a YAML mapping")
            text = dump_location_card(migrate_location_card(loaded, relative=relative))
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
    """Run location card migration."""
    args = parse_args()
    converted, errors = migrate_locations(args.source, args.dest, dry_run=args.dry_run)
    action = "Would migrate" if args.dry_run else "Migrated"
    print(f"{action} {converted} location cards to {args.dest}")
    if errors:
        print(f"{len(errors)} location file(s) failed:")
        for message in errors:
            print(f"  {message}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
