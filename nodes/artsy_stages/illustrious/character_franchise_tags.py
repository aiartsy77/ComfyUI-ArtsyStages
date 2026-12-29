"""Franchise tag inference for Illustrious character cards."""

from __future__ import annotations

import re
from typing import Any

FRANCHISE_TAGS: tuple[str, ...] = (
    "resident_evil",
    "final_fantasy",
    "taimanin",
    "tomb_raider",
    "disney",
    "kuroinu",
    "street_fighter",
    "kangoku",
)
MANAGED_FRANCHISE_TAGS = frozenset(FRANCHISE_TAGS)


def _tag_sort_key(tag: str) -> tuple[int, int | str]:
    try:
        return (0, FRANCHISE_TAGS.index(tag))
    except ValueError:
        return (1, tag)


def character_card_combined_text(card: dict[str, Any], *, rel_path: str = "") -> str:
    """Lowercased searchable text from card fields and path."""
    parts = [
        rel_path,
        card.get("id"),
        card.get("name"),
        card.get("prefix"),
        card.get("trigger"),
        card.get("lora"),
    ]
    return " ".join(str(part) for part in parts if part).lower()


def infer_franchise_tags(card: dict[str, Any], *, rel_path: str = "") -> list[str]:
    """Return franchise tags inferred from id, path, and LoRA metadata."""
    text = character_card_combined_text(card, rel_path=rel_path)
    tags: set[str] = set()
    if "disney" in text:
        tags.add("disney")
    if "kuroinu" in text:
        tags.add("kuroinu")
    if "taimanin" in text:
        tags.add("taimanin")
    if "kangoku" in text:
        tags.add("kangoku")
    if (
        re.search(r"\bff[_/]", text)
        or "ff__" in text
        or re.search(r"\btifa\b", text)
        or re.search(r"\baerith\b", text)
    ):
        tags.add("final_fantasy")
    if re.search(r"\blara[\W_]", text) or re.search(r"\blara$", text):
        tags.add("tomb_raider")
    if re.search(r"\bsf[_/]", text) or re.search(r"\bcf_chun", text) or "chun-li" in text or "chun_li" in text:
        tags.add("street_fighter")
    if "ada_wong" in text or "ada-wong" in text or "resident_evil" in text or "resident evil" in text:
        tags.add("resident_evil")
    return sorted(tags, key=_tag_sort_key)


def normalize_character_card_tags(card: dict[str, Any], *, rel_path: str = "") -> list[str]:
    """Merge inferred franchise tags with any non-franchise tags already on the card."""
    old_tags = {str(tag).strip().lower() for tag in (card.get("tags") or []) if str(tag).strip()}
    preserved = old_tags - MANAGED_FRANCHISE_TAGS
    merged = preserved | set(infer_franchise_tags(card, rel_path=rel_path))
    return sorted(merged, key=_tag_sort_key)


def normalize_tag_list(raw: Any) -> list[str]:
    """Coerce catalog tag lists to trimmed lowercase strings."""
    if not isinstance(raw, list):
        return []
    seen: set[str] = set()
    tags: list[str] = []
    for item in raw:
        tag = str(item or "").strip().lower()
        if not tag or tag in seen:
            continue
        seen.add(tag)
        tags.append(tag)
    return tags