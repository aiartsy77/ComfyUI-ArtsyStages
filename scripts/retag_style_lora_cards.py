#!/usr/bin/env python3
"""Normalize tags on Illustrious / Krea 2 style LoRA card YAML files."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import yaml

PACK_ROOT = Path(__file__).resolve().parents[1]
CARD_EXTENSIONS = {".yaml", ".yml"}

FRANCHISE_ORDER = ("kuroinu", "taimanin", "kangoku")
LOOK_TAGS = frozenset({"2d", "3d", "realistic"})
MANAGED_TAGS = LOOK_TAGS | frozenset({"pit", "milkfactory", "murakami"}) | frozenset(FRANCHISE_ORDER)
TAG_ORDER = ["2d", "3d", "realistic", "pit", "milkfactory", "murakami", *FRANCHISE_ORDER]


def _card_dirs() -> list[tuple[Path, str]]:
    return [(PACK_ROOT / "cards" / "illustrious" / "styles", "style")]


def _combined_text(card: dict) -> str:
    parts = [
        card.get("name"),
        card.get("id"),
        card.get("lora"),
        card.get("path"),
        card.get("trigger"),
        card.get("notes"),
    ]
    tags = card.get("tags") or []
    return " ".join(str(part) for part in parts if part) + " " + " ".join(str(tag) for tag in tags)


def _franchise_from_title(card: dict) -> str:
    title = f"{card.get('name', '')} {card.get('id', '')}".lower()
    for franchise in FRANCHISE_ORDER:
        if franchise in title:
            return franchise
    return ""


def _is_murakami_lora(card: dict) -> bool:
    text = (
        f"{card.get('name', '')} {card.get('id', '')} {card.get('lora', '')} {card.get('path', '')}"
    ).lower()
    return "murakami" in text or "teruaki" in text


def _is_milkfactory(text: str) -> bool:
    lowered = text.lower()
    if "motto" in lowered:
        return True
    if "milk factory" in lowered or "milkfactory" in lowered:
        return True
    return "derauea" in lowered


def _has_toon(card: dict) -> bool:
    if "toon" in str(card.get("name", "")).lower():
        return True
    return any("toon" in str(tag).lower() for tag in card.get("tags") or [])


def _has_pit(card: dict) -> bool:
    return bool(re.search(r"\bpit\b", _combined_text(card), flags=re.IGNORECASE))


def _infer_look_tags(card: dict) -> set[str]:
    """Re-add look tags from card titles/paths when older runs stripped them."""
    text = f"{card.get('name', '')} {card.get('id', '')} {card.get('path', '')} {card.get('lora', '')}".lower()
    hints: set[str] = set()
    if re.search(r"3d|3dcg|pixar|claude3d|ssurface3d|chittercg|detail.enhancer.3d", text):
        hints.add("3d")
    if re.search(r"realistic|semi[- ]?real|semireal|ethereal.realism", text):
        hints.add("realistic")
    return hints


def _tag_sort_key(tag: str) -> tuple[int, int | str]:
    try:
        return (0, TAG_ORDER.index(tag))
    except ValueError:
        return (1, tag)


def retag_style_card(card: dict) -> dict:
    """Apply franchise, studio, and look tag rules to one style card mapping."""
    text = _combined_text(card)
    old_tags = {str(tag).strip().lower() for tag in (card.get("tags") or []) if str(tag).strip()}
    preserved = {tag for tag in old_tags if tag not in MANAGED_TAGS}
    tags: set[str] = set(preserved)
    for look in LOOK_TAGS:
        if look in old_tags:
            tags.add(look)
    tags.update(_infer_look_tags(card))

    franchise = _franchise_from_title(card)
    if franchise:
        tags.add(franchise)

    if _is_milkfactory(text):
        tags.add("milkfactory")
    if _has_toon(card):
        tags.add("2d")
    if _has_pit(card):
        tags.add("pit")

    had_murakami = "murakami" in old_tags
    if franchise == "kuroinu":
        tags.discard("murakami")
    elif franchise == "taimanin":
        tags.add("murakami")
    elif franchise == "kangoku":
        if _is_murakami_lora(card):
            tags.add("murakami")
    elif _is_murakami_lora(card):
        tags.add("murakami")

    if had_murakami and "murakami" not in tags:
        tags.add("2d")

    card["tags"] = sorted(tags, key=_tag_sort_key)
    return card


def iter_card_files(root: Path):
    if not root.is_dir():
        return
    for path in sorted(root.rglob("*")):
        if path.suffix.lower() in CARD_EXTENSIONS and path.is_file():
            yield path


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
        raise ValueError(f"No tags: section in {path}")
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def process_file(path: Path, *, dry_run: bool) -> bool:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    before = list(data.get("tags") or [])
    after = retag_style_card(dict(data)).get("tags") or []
    if before == after:
        return False
    rel = path.relative_to(PACK_ROOT)
    print(f"{'would update' if dry_run else 'update'} {rel.as_posix()}")
    print(f"  tags: {before} -> {after}")
    if not dry_run:
        _write_tags(path, [str(tag) for tag in after])
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Write changes (default is dry-run).")
    args = parser.parse_args()
    dry_run = not args.write
    changed = 0
    for root, _card_type in _card_dirs():
        for path in iter_card_files(root):
            if process_file(path, dry_run=dry_run):
                changed += 1
    print(f"{'Would change' if dry_run else 'Changed'} {changed} card(s).")
    if dry_run and changed:
        print("Re-run with --write to apply.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())