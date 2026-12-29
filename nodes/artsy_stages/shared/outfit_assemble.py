"""Compile Build Outfit YAML into clothing prompt slots (danbooru or natural language)."""

from __future__ import annotations

import re
from typing import Any, Literal

import yaml

FormatStyle = Literal["danbooru", "natural"]

_SIMPLE_ROOTS = frozenset(
    {
        "skirt",
        "dress",
        "top",
        "shirt",
        "blouse",
        "pants",
        "trousers",
        "jeans",
        "shorts",
        "leotard",
        "bodysuit",
        "swimsuit",
        "jacket",
        "blazer",
        "coat",
        "cardigan",
        "robe",
        "bra",
        "bikini",
        "gown",
        "romper",
        "jumpsuit",
        "wetsuit",
        "neckerchief",
        "ribbon",
        "tie",
        "hat",
        "cap",
        "socks",
        "stockings",
        "pantyhose",
        "heels",
        "boots",
        "sneakers",
        "sandals",
        "flats",
        "loafers",
        "earrings",
        "necklace",
        "bracelet",
        "bangle",
        "wristband",
        "panties",
        "thong",
        "sarong",
    }
)

_UPPER_SLOTS = frozenset(
    {
        "jacket",
        "top",
        "bikini_top",
        "one_piece",
        "outerwear",
        "blazer",
        "dress",
        "bra",
        "neckwear",
    }
)
_LOWER_SLOTS = frozenset({"bottoms", "bottom", "skirt"})
_EXTRA_SLOTS = frozenset({"robe", "cover_up", "cheerleader_jacket", "idol_jacket"})

_FOOTWEAR_ALIASES: dict[str, tuple[str, ...]] = {
    "heels": ("heels", "high heels"),
    "high_heels": ("high heels", "heels"),
    "platform_heels": ("platform heels", "heels"),
    "knee_boots": ("knee boots", "boots"),
    "boots": ("boots",),
    "sneakers": ("sneakers",),
    "sandals": ("sandals",),
    "flats": ("flats",),
    "loafers": ("loafers",),
    "dress_shoes": ("dress shoes",),
}


def _as_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _mapping(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _join_prompt(*parts: str) -> str:
    cleaned = [part.strip().strip(",") for part in parts if part and part.strip()]
    return ", ".join(cleaned)


def _join_natural(*parts: str) -> str:
    cleaned = [part.strip().rstrip(".") for part in parts if part and part.strip()]
    return ". ".join(cleaned) + ("." if cleaned else "")


def parse_outfit_yaml(text: str) -> dict[str, Any]:
    """Parse outfit YAML from Build Outfit; return a mapping or an empty dict."""
    raw = _as_text(text)
    if not raw:
        return {}
    loaded = yaml.safe_load(raw)
    return loaded if isinstance(loaded, dict) else {}


_GARMENT_KEY_ALIASES: dict[str, str] = {
    "sundress": "summer_dress",
}

# Extra prompt phrases appended when compiling certain catalog keys (not separate dropdown entries).
_GARMENT_EXTRA_PHRASES: dict[str, tuple[str, ...]] = {
    "summer_dress": ("short dress", "sundress"),
}


def _catalog_words(key: str) -> str:
    return _as_text(key).replace("_", " ")


def _canonical_garment_key(garment: str) -> str:
    key = _as_text(garment).lower()
    return _GARMENT_KEY_ALIASES.get(key, key)


def _simple_garment_root(garment: str) -> str:
    """Return the trailing noun used for color/fabric tags (e.g. skirt in mini_skirt)."""
    key = _canonical_garment_key(garment)
    if not key or key == "none":
        return ""
    tokens = key.split("_")
    for token in reversed(tokens):
        if token in _SIMPLE_ROOTS:
            return token
    return tokens[-1]


def _garment_modifier_phrase(garment: str) -> str:
    """Return a modifier phrase for the garment, or the bare root when there are no modifiers."""
    key = _canonical_garment_key(garment)
    if not key or key == "none":
        return ""
    full = _catalog_words(key)
    simple = _simple_garment_root(key)
    if full == simple:
        return simple
    return full


def _effective_color(color: str, shared_color: str) -> str:
    text = _as_text(color).lower()
    if text == "match_outfit":
        shared = _as_text(shared_color).lower()
        return shared if shared and shared not in ("none", "match_outfit") else ""
    if text in ("", "none"):
        return ""
    return text


def danbooru_tags_for_garment(garment: str, color: str, fabric: str, *, shared_color: str = "") -> list[str]:
    """Decompose a garment piece into short danbooru tags (modifier, color, fabric + root)."""
    key = _canonical_garment_key(garment)
    if not key or key == "none":
        return []
    simple_root = _simple_garment_root(key)
    modifier_phrase = _garment_modifier_phrase(key)
    tags: list[str] = []
    seen: set[str] = set()

    def add(tag: str) -> None:
        cleaned = re.sub(r"\s+", " ", _as_text(tag)).strip()
        lowered = cleaned.lower()
        if not cleaned or lowered in seen:
            return
        seen.add(lowered)
        tags.append(cleaned)

    add(modifier_phrase)
    for extra in _GARMENT_EXTRA_PHRASES.get(key, ()):
        add(extra)
    effective = _effective_color(color, shared_color)
    if effective:
        add(f"{_catalog_words(effective)} {simple_root}")
    fabric_text = _as_text(fabric).lower()
    if fabric_text and fabric_text != "none":
        add(f"{_catalog_words(fabric_text)} {simple_root}")
    return tags


def danbooru_tags_for_accessory(kind: str, color: str, *, shared_color: str = "") -> list[str]:
    """Turn footwear/headwear/hosiery/jewelry keys into danbooru tags."""
    key = _as_text(kind).lower()
    if not key or key == "none":
        return []
    if key in _FOOTWEAR_ALIASES:
        tags = list(_FOOTWEAR_ALIASES[key])
    else:
        tags = [_catalog_words(key)]
    effective = _effective_color(color, shared_color)
    if effective:
        primary = tags[0]
        tags.insert(0, f"{_catalog_words(effective)} {primary}")
    return tags


def natural_phrase_for_garment(garment: str, color: str, fabric: str, *, shared_color: str = "") -> str:
    key = _canonical_garment_key(garment)
    if not key or key == "none":
        return ""
    words: list[str] = []
    effective = _effective_color(color, shared_color)
    if effective:
        words.append(_catalog_words(effective))
    fabric_text = _as_text(fabric).lower()
    if fabric_text and fabric_text != "none":
        words.append(_catalog_words(fabric_text))
    lead = " ".join(words + [_catalog_words(key)]) if words else _catalog_words(key)
    extras = _GARMENT_EXTRA_PHRASES.get(key, ())
    if not extras:
        return lead
    return lead + ", " + ", ".join(extras)


def natural_phrase_for_accessory(kind: str, color: str, *, shared_color: str = "") -> str:
    key = _as_text(kind).lower()
    if not key or key == "none":
        return ""
    words: list[str] = []
    effective = _effective_color(color, shared_color)
    if effective:
        words.append(_catalog_words(effective))
    words.append(_catalog_words(key))
    return " ".join(words)


def _iter_mode_pieces(outfit: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """Yield (slot name, piece block) for garment pieces in the active outfit mode."""
    mode = _as_text(outfit.get("mode"))
    pieces: list[tuple[str, dict[str, Any]]] = []
    if mode == "one_piece":
        for name in ("one_piece", "outerwear"):
            block = _mapping(outfit.get(name))
            if block:
                pieces.append((name, block))
    elif mode == "separates":
        for name in ("jacket", "top", "bottoms"):
            block = _mapping(outfit.get(name))
            if block:
                pieces.append((name, block))
    elif mode == "set":
        set_block = _mapping(outfit.get("set"))
        kind = _as_text(set_block.get("kind"))
        nested = _mapping(set_block.get(kind))
        if kind == "bikini":
            if nested:
                pieces.append(("bikini_top", _mapping(nested.get("top"))))
                pieces.append(("bottom", _mapping(nested.get("bottom"))))
                pieces.append(("cover_up", _mapping(nested.get("cover_up"))))
        elif kind == "lingerie":
            pieces.append(("bra", _mapping(nested.get("bra"))))
            pieces.append(("bottom", _mapping(nested.get("bottom"))))
            pieces.append(("robe", _mapping(nested.get("robe"))))
        elif kind == "cheerleader":
            pieces.append(("top", _mapping(nested.get("top"))))
            pieces.append(("skirt", _mapping(nested.get("skirt"))))
            pieces.append(("cheerleader_jacket", _mapping(nested.get("jacket"))))
        elif kind == "school_uniform":
            for name in ("top", "bottoms", "neckwear"):
                pieces.append((name, _mapping(nested.get(name))))
            if _as_text(nested.get("style")) == "blazer":
                pieces.append(("blazer", _mapping(nested.get("blazer"))))
        elif kind == "service_uniform":
            style = _as_text(nested.get("style"))
            if style in ("military", "police"):
                pieces.append(("jacket", _mapping(nested.get("jacket"))))
            pieces.append(("top", _mapping(nested.get("top"))))
            pieces.append(("bottoms", _mapping(nested.get("bottoms"))))
        elif kind == "idol":
            layout = _as_text(nested.get("layout"))
            if layout == "dress":
                pieces.append(("dress", _mapping(nested.get("dress"))))
            else:
                pieces.append(("top", _mapping(nested.get("top"))))
                pieces.append(("skirt", _mapping(nested.get("skirt"))))
            jacket = _mapping(nested.get("jacket"))
            if _as_text(jacket.get("garment")) not in ("", "none"):
                pieces.append(("idol_jacket", jacket))
        elif kind == "magical_girl":
            pieces.append(("dress", _mapping(nested.get("dress"))))
    return pieces


def _piece_tokens(
    piece: dict[str, Any],
    slot: str,
    *,
    style: FormatStyle,
    shared_color: str,
) -> list[str]:
    garment = _as_text(piece.get("garment"))
    color = _as_text(piece.get("color"))
    fabric = _as_text(piece.get("fabric"))
    if style == "danbooru":
        return danbooru_tags_for_garment(garment, color, fabric, shared_color=shared_color)
    phrase = natural_phrase_for_garment(garment, color, fabric, shared_color=shared_color)
    return [phrase] if phrase else []


def _accessory_tokens(
    piece: dict[str, Any],
    *,
    style: FormatStyle,
    shared_color: str,
) -> list[str]:
    kind = _as_text(piece.get("type"))
    color = _as_text(piece.get("color"))
    if style == "danbooru":
        return danbooru_tags_for_accessory(kind, color, shared_color=shared_color)
    phrase = natural_phrase_for_accessory(kind, color, shared_color=shared_color)
    return [phrase] if phrase else []


def assemble_clothing_slots(outfit: dict[str, Any], *, style: FormatStyle = "danbooru") -> dict[str, str]:
    """Map outfit YAML dict to clothing-card slots (upper_body, lower_body, …)."""
    shared_color = _as_text(_mapping(outfit.get("set")).get("shared_color"))
    buckets: dict[str, list[str]] = {
        "upper_body": [],
        "lower_body": [],
        "extra_front": [],
        "extra_rear": "",
        "footwear": [],
    }
    for slot, piece in _iter_mode_pieces(outfit):
        tokens = _piece_tokens(piece, slot, style=style, shared_color=shared_color)
        if not tokens:
            continue
        if slot in _LOWER_SLOTS:
            buckets["lower_body"].extend(tokens)
        elif slot in _EXTRA_SLOTS:
            buckets["extra_front"].extend(tokens)
        else:
            buckets["upper_body"].extend(tokens)
    for key in ("footwear", "headwear", "hosiery"):
        block = _mapping(outfit.get(key))
        tokens = _accessory_tokens(block, style=style, shared_color=shared_color)
        if key == "footwear":
            buckets["footwear"].extend(tokens)
        else:
            buckets["extra_front"].extend(tokens)
    jewelry = _mapping(outfit.get("jewelry"))
    for slot in ("earrings", "necklace", "wrist"):
        block = _mapping(jewelry.get(slot))
        buckets["extra_front"].extend(_accessory_tokens(block, style=style, shared_color=shared_color))
    join = _join_prompt if style == "danbooru" else _join_natural
    return {
        "upper_body": join(*buckets["upper_body"]),
        "lower_body": join(*buckets["lower_body"]),
        "extra_front": join(*buckets["extra_front"]),
        "extra_rear": "",
        "footwear": join(*buckets["footwear"]),
        "lora": "",
    }


def assemble_clothing_from_yaml(text: str, *, style: FormatStyle = "danbooru") -> dict[str, str]:
    """Parse outfit YAML and return clothing slot strings."""
    return assemble_clothing_slots(parse_outfit_yaml(text), style=style)