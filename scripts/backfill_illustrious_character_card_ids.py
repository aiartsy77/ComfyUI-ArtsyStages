#!/usr/bin/env python3
"""Set id on Illustrious character cards when missing or empty, using the top-level lora tag."""

from __future__ import annotations

import argparse
import importlib.util
import re
from pathlib import Path

import yaml

PACK_ROOT = Path(__file__).resolve().parents[1]
CHAR_DIR = PACK_ROOT / "cards" / "illustrious" / "characters"
TEMPLATE_NAMES = frozenset({"character_card.yaml"})
CARD_EXTENSIONS = {".yaml", ".yml"}

_ID_LINE_RE = re.compile(r"^id:\s*(.*)\s*$")


def _load_parse_lora_tags():
    loras_path = PACK_ROOT / "nodes" / "artsy_stages" / "generic" / "loras.py"
    spec = importlib.util.spec_from_file_location("artsy_loras", loras_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {loras_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.parse_lora_tags


parse_lora_tags = _load_parse_lora_tags()


def _yaml_scalar(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def character_id_from_lora(lora_field: str) -> str:
    """Return the LoRA name from the card's top-level lora property."""
    tags = parse_lora_tags(str(lora_field or "").strip())
    return str(tags[0]["name"]).strip() if tags else ""


def needs_id_backfill(data: dict) -> bool:
    if "id" not in data:
        return True
    value = data.get("id")
    if value is None:
        return True
    return str(value).strip() == ""


def iter_character_cards():
    if not CHAR_DIR.is_dir():
        return
    for path in sorted(CHAR_DIR.rglob("*")):
        if path.suffix.lower() not in CARD_EXTENSIONS or not path.is_file():
            continue
        if path.name in TEMPLATE_NAMES:
            continue
        yield path


def _set_id_line(lines: list[str], new_id: str) -> list[str]:
    scalar = _yaml_scalar(new_id)
    out: list[str] = []
    replaced = False
    for line in lines:
        if _ID_LINE_RE.match(line):
            out.append(f"id: {scalar}")
            replaced = True
            continue
        out.append(line)
    if not replaced:
        out.insert(0, f"id: {scalar}")
    return out


def process_file(path: Path, *, dry_run: bool) -> bool:
    text = path.read_text(encoding="utf-8")
    data = yaml.safe_load(text) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Character card must be a mapping: {path}")
    if not needs_id_backfill(data):
        return False
    new_id = character_id_from_lora(str(data.get("lora") or ""))
    if not new_id:
        rel = path.relative_to(PACK_ROOT)
        print(f"skip {rel.as_posix()} (empty id and no parseable lora tag)")
        return False
    rel = path.relative_to(PACK_ROOT)
    print(f"{'would set' if dry_run else 'set'} {rel.as_posix()} id -> {new_id!r}")
    if not dry_run:
        updated = _set_id_line(text.splitlines(), new_id)
        path.write_text("\n".join(updated) + "\n", encoding="utf-8")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Write changes (default is dry-run).")
    args = parser.parse_args()
    dry_run = not args.write
    changed = 0
    for path in iter_character_cards():
        if process_file(path, dry_run=dry_run):
            changed += 1
    print(f"{'Would change' if dry_run else 'Changed'} {changed} card(s).")
    if dry_run and changed:
        print("Re-run with --write to apply.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())