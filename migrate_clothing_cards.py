"""Migrate old PeerNodes wardrobe cards and restore character outfit LoRAs."""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import Any

import yaml

from nodes.artsy_stages.clothing_cards import dump_clothing_card, normalize_clothing_card

PACK_ROOT = Path(__file__).resolve().parent
DEFAULT_WARDROBE_SOURCE = Path(
    r"D:\ai\ComfyUI_windows_portable\ComfyUI\custom_nodes\ComfyUI-peernodes\cards_wardrobe"
)
DEFAULT_CHARACTER_SOURCE = Path(
    r"D:\ai\ComfyUI_windows_portable\ComfyUI\custom_nodes\ComfyUI-peernodes\cards_characters"
)
DEFAULT_CLOTHING_DEST = PACK_ROOT / "cards" / "clothing"
DEFAULT_CHARACTER_DEST = PACK_ROOT / "cards" / "characters"
CARD_EXTENSIONS = {".yaml", ".yml"}
_EXTRA_REAR = re.compile(r"^(\s*extra_rear:\s*.*)$", re.MULTILINE)
_EXTRA_LINE = re.compile(r"^extra:\s*(.*)$", re.MULTILINE)


def _as_text(value: Any) -> str:
    """Coerce a YAML scalar to a stripped string."""
    if value is None:
        return ""
    return str(value).strip()


def _mapping(value: Any) -> dict[str, Any]:
    """Return a dict or an empty mapping."""
    return value if isinstance(value, dict) else {}


def _yaml_scalar(value: str) -> str:
    """Dump a string scalar with stable quoting."""
    dumped = yaml.safe_dump(
        value,
        default_style='"',
        allow_unicode=True,
        width=1000,
    ).strip()
    return dumped


def iter_yaml_files(source: Path) -> list[Path]:
    """Return YAML files under a source directory, including subfolders."""
    files = [
        path
        for path in source.rglob("*")
        if path.is_file() and path.suffix.lower() in CARD_EXTENSIONS
    ]
    files.sort(key=lambda path: str(path).lower())
    return files


def migrate_wardrobe_card(old: dict[str, Any], *, fallback_id: str) -> dict[str, Any]:
    """Map one old wardrobe card onto the clothing card template."""
    return normalize_clothing_card(old, fallback_id=fallback_id)


def migrate_wardrobe(source: Path, dest: Path, *, dry_run: bool = False) -> tuple[int, list[str]]:
    """Migrate every wardrobe card into dest, preserving relative folders."""
    if not source.is_dir():
        raise FileNotFoundError(f"Wardrobe folder not found: {source}")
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
            text = dump_clothing_card(migrate_wardrobe_card(loaded, fallback_id=src_path.stem))
            if not dry_run:
                dest_path.parent.mkdir(parents=True, exist_ok=True)
                dest_path.write_text(text, encoding="utf-8")
            converted += 1
        except (OSError, ValueError, yaml.YAMLError) as exc:
            errors.append(f"{relative.as_posix()}: {exc}")
    return converted, errors


def _insert_clothing_lora(text: str, lora_value: str) -> str:
    """Insert or replace clothing.lora after extra_rear without rewriting the card."""
    if re.search(r"^clothing:\s*$", text, re.MULTILINE) is None:
        return text
    clothing_match = re.search(r"^clothing:\s*\n((?:[ \t]+.*\n)*)", text, re.MULTILINE)
    if clothing_match is None:
        return text
    block = clothing_match.group(1)
    if re.search(r"^[ \t]+lora:\s*", block, re.MULTILINE):
        new_block = re.sub(
            r"^([ \t]+)lora:\s*.*$",
            rf"\1lora: {_yaml_scalar(lora_value)}",
            block,
            count=1,
            flags=re.MULTILINE,
        )
    else:
        replaced, count = _EXTRA_REAR.subn(
            rf"\1\n  lora: {_yaml_scalar(lora_value)}",
            block,
            count=1,
        )
        if count:
            new_block = replaced
        else:
            new_block = block.rstrip("\n") + f"\n  lora: {_yaml_scalar(lora_value)}\n"
    start, end = clothing_match.span(1)
    return text[:start] + new_block + text[end:]


def _append_extra(text: str, prompt: str) -> str:
    """Append an outfit trigger to extra when it is not already present."""
    wanted = _as_text(prompt)
    if not wanted:
        return text
    match = _EXTRA_LINE.search(text)
    if match is None:
        return text.rstrip() + f"\nextra: {_yaml_scalar(wanted)}\n"
    raw = match.group(1).strip()
    current = ""
    if raw:
        try:
            loaded = yaml.safe_load(raw)
            current = _as_text(loaded)
        except yaml.YAMLError:
            current = raw.strip("\"'")
    if wanted.lower() in current.lower():
        return text
    joined = ", ".join(part for part in (current, wanted) if part)
    return text[: match.start()] + f"extra: {_yaml_scalar(joined)}" + text[match.end() :]


def restore_character_outfits(
    source: Path,
    dest: Path,
    *,
    dry_run: bool = False,
) -> tuple[int, int, list[str]]:
    """Add clothing.lora to migrated character cards and restore old outfit LoRAs."""
    if not dest.is_dir():
        raise FileNotFoundError(f"Character cards folder not found: {dest}")
    updated = 0
    restored = 0
    errors: list[str] = []
    old_index: dict[str, dict[str, Any]] = {}
    if source.is_dir():
        for src_path in iter_yaml_files(source):
            relative = src_path.relative_to(source).as_posix()
            try:
                loaded = yaml.safe_load(src_path.read_text(encoding="utf-8"))
            except (OSError, yaml.YAMLError) as exc:
                errors.append(f"{relative}: {exc}")
                continue
            if isinstance(loaded, dict):
                old_index[relative] = loaded
                old_index[src_path.name] = loaded

    for dest_path in iter_yaml_files(dest):
        relative = dest_path.relative_to(dest).as_posix()
        try:
            text = dest_path.read_text(encoding="utf-8")
            old = old_index.get(relative) or old_index.get(dest_path.name) or {}
            override = _mapping(old.get("outfit_override"))
            clothing = _mapping(old.get("clothing"))
            lora_value = _as_text(clothing.get("lora") or override.get("lora"))
            next_text = _insert_clothing_lora(text, lora_value)
            next_text = _append_extra(next_text, _as_text(override.get("prompt")))
            if next_text != text:
                if not dry_run:
                    dest_path.write_text(next_text, encoding="utf-8")
                updated += 1
                if lora_value:
                    restored += 1
        except (OSError, ValueError, yaml.YAMLError) as exc:
            errors.append(f"{relative}: {exc}")
    return updated, restored, errors


def parse_args() -> argparse.Namespace:
    """Parse command-line options."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wardrobe-source", type=Path, default=DEFAULT_WARDROBE_SOURCE)
    parser.add_argument("--character-source", type=Path, default=DEFAULT_CHARACTER_SOURCE)
    parser.add_argument("--clothing-dest", type=Path, default=DEFAULT_CLOTHING_DEST)
    parser.add_argument("--character-dest", type=Path, default=DEFAULT_CHARACTER_DEST)
    parser.add_argument("--skip-wardrobe", action="store_true")
    parser.add_argument("--skip-characters", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def main() -> int:
    """Run wardrobe migration and character outfit restoration."""
    args = parse_args()
    status = 0
    if not args.skip_wardrobe:
        converted, errors = migrate_wardrobe(
            args.wardrobe_source,
            args.clothing_dest,
            dry_run=args.dry_run,
        )
        action = "Would migrate" if args.dry_run else "Migrated"
        print(f"{action} {converted} clothing cards to {args.clothing_dest}")
        if errors:
            status = 1
            print(f"{len(errors)} wardrobe file(s) failed:")
            for message in errors:
                print(f"  {message}")
    if not args.skip_characters:
        updated, restored, errors = restore_character_outfits(
            args.character_source,
            args.character_dest,
            dry_run=args.dry_run,
        )
        action = "Would update" if args.dry_run else "Updated"
        print(f"{action} {updated} character cards; restored {restored} outfit LoRAs")
        if errors:
            status = 1
            print(f"{len(errors)} character file(s) failed:")
            for message in errors:
                print(f"  {message}")
    return status


if __name__ == "__main__":
    raise SystemExit(main())
