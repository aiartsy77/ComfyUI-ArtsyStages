#!/usr/bin/env python3
"""Set franchise tags on Illustrious character card YAML files."""

from __future__ import annotations

import argparse
import importlib.util
from pathlib import Path

import yaml

PACK_ROOT = Path(__file__).resolve().parents[1]


def _load_normalize():
    module_path = (
        PACK_ROOT / "nodes" / "artsy_stages" / "illustrious" / "character_franchise_tags.py"
    )
    spec = importlib.util.spec_from_file_location("character_franchise_tags", module_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load franchise tag module from {module_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.normalize_character_card_tags


normalize_character_card_tags = _load_normalize()

CHARACTERS_DIR = PACK_ROOT / "cards" / "illustrious" / "characters"
CARD_EXTENSIONS = {".yaml", ".yml"}


def _write_tags(path: Path, tags: list[str]) -> None:
    lines = path.read_text(encoding="utf-8").splitlines()
    out: list[str] = []
    index = 0
    replaced = False
    while index < len(lines):
        line = lines[index]
        if line.startswith("tags:"):
            replaced = True
            if tags:
                out.append("tags:")
                out.extend(f'  - "{tag}"' for tag in tags)
            else:
                out.append("tags: []")
            index += 1
            while index < len(lines) and lines[index].startswith("  -"):
                index += 1
            continue
        out.append(line)
        index += 1
    if not replaced:
        insert_at = 0
        for idx, line in enumerate(out):
            if line.startswith(("prefix:", "trigger:", "lora:", "name:", "id:")):
                insert_at = idx + 1
        tag_lines = ["tags: []"] if not tags else ["tags:"] + [f'  - "{tag}"' for tag in tags]
        out = out[:insert_at] + tag_lines + out[insert_at:]
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def process_file(path: Path, *, dry_run: bool) -> bool:
    rel = path.relative_to(CHARACTERS_DIR).as_posix()
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        return False
    before = [str(tag) for tag in (data.get("tags") or [])]
    after = [str(tag) for tag in normalize_character_card_tags(data, rel_path=rel)]
    if before == after:
        return False
    rel_disp = path.relative_to(PACK_ROOT).as_posix()
    print(f"{'would update' if dry_run else 'update'} {rel_disp}")
    print(f"  tags: {before} -> {after}")
    if not dry_run:
        _write_tags(path, after)
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Write changes (default is dry-run).")
    args = parser.parse_args()
    dry_run = not args.write
    changed = 0
    for path in sorted(CHARACTERS_DIR.rglob("*")):
        if path.suffix.lower() not in CARD_EXTENSIONS or not path.is_file():
            continue
        if process_file(path, dry_run=dry_run):
            changed += 1
    print(f"{'Would change' if dry_run else 'Changed'} {changed} card(s).")
    if dry_run and changed:
        print("Re-run with --write to apply.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())