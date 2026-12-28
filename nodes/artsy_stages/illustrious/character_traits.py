"""Optional character-card trait overrides."""

from __future__ import annotations

import copy
import re
from typing import Any, Callable

from .cards import CHARACTER_CARD_TEMPLATE, _apply_defaults, empty_character_card

PASSTHROUGH = "passthrough"
NONE = "none"
BEAUTIFULLY_STYLED_HAIR = "beautifully styled hair"

EYE_COLORS = (
    "blue",
    "aqua",
    "green",
    "brown",
    "red",
    "pink",
    "purple",
    "orange",
    "black",
    "hazel",
    "yellow",
)
SKIN_OPTIONS = {
    "skip": "",
    "white": "white skin",
    "caucasian": "caucasian",
    "pale": "pale skin",
    "fair": "fair skin",
    "light": "light skin",
    "tanned": "tanned skin",
    "olive": "olive skin",
    "brown": "brown skin",
    "dark": "dark-skinned female",
    "black": "black skin",
}
HAIR_COLORS = (
    "white",
    "bleach blonde",
    "blonde",
    "light brown",
    "brown",
    "dark brown",
    "black",
    "red",
    "orange",
    "pink",
    "purple",
    "yellow",
)
HAIR_LENGTHS = ("long", "medium", "short")
HAIR_STYLES = {
    "straight": "straight hair",
    "wavy": "wavy hair",
    "curly": "curly hair",
    "large curls": "large curls",
    "ponytail": "ponytail",
    "drill ponytail": "drill ponytail",
    "twin tails": "twintails",
    "twin drills": "twin drills",
    "twin buns": "twin buns",
    "single braid": "single braid",
    "updo hair": "updo hair",
}
HAIR_BANGS = (
    "bangs",
    "blunt bangs",
    "parted bangs",
    "swept bangs",
    "long bangs",
    "hair over one eye",
    "hair between eyes",
)
BREAST_SIZES = ("small", "medium", "large", "huge", "massive")

EYE_CHOICES = [PASSTHROUGH, *EYE_COLORS]
SKIN_CHOICES = [PASSTHROUGH, *SKIN_OPTIONS]
HAIR_COLOR_CHOICES = [PASSTHROUGH, *HAIR_COLORS]
HAIR_LENGTH_CHOICES = [PASSTHROUGH, *HAIR_LENGTHS, NONE]
HAIR_STYLE_CHOICES = [PASSTHROUGH, *HAIR_STYLES]
HAIR_BANGS_CHOICES = [PASSTHROUGH, NONE, *HAIR_BANGS]
BREAST_CHOICES = [PASSTHROUGH, *BREAST_SIZES]

_KNOWN_EYE_COLORS = (
    *EYE_COLORS,
    "grey",
    "gray",
    "amber",
    "olive",
    "gold",
    "ruby",
    "silver",
)
_EYE_COLOR_RE = re.compile(
    r"^(?:(?:light|dark|bright)\s+)?(?:"
    + "|".join(re.escape(color) for color in _KNOWN_EYE_COLORS)
    + r")\s+eyes$"
)
_HAIR_LENGTH_RE = re.compile(r"^(?:(?:very|absurdly)\s+)?(?:short|medium|long)\s+hair$")
_MIXED_LENGTH_COLOR_RE = re.compile(
    r"^(?P<length>(?:(?:very|absurdly)\s+)?(?:short|medium|long))\s+(?P<color>.+)\s+hair$"
)
_HAIR_STYLE_RES = (
    re.compile(r"^(?:straight|wavy|curly|messy|flipped|silk|big)\s+hair$"),
    re.compile(r"^large curls$"),
    re.compile(r"^(?:.*\s)?(?:drill\s+)?ponytail$"),
    re.compile(r"^(?:.*\s)?(?:twin\s*tails|twintails)$"),
    re.compile(r"^(?:twin drills|drill hair)$"),
    re.compile(r"^(?:twin buns|double(?: hair)? bun|hair bun|single hair bun)$"),
    re.compile(r"^(?:.*\s)?braid$"),
    re.compile(r"^(?:updo(?: hair)?|tied hair)$"),
)
_BANGS_EXACT = {
    "hair over one eye",
    "hair between eyes",
    "hair over eyes",
    "hair bangs",
}
_SKIN_TONE_EXACT = {
    "perfect smooth skin",
    "white skin",
    "caucasian",
    "light skin",
    "brown skin",
    "black skin",
    "tanned skin",
    "tan skin",
    "tan",
    "tanned skinned female",
    "dark skin",
    "dark skinned female",
    "dark-skinned female",
    "pale skin",
    "fair skin",
    "olive skin",
}
_BREAST_RE = re.compile(
    r"^(?:(?:flat chest)|(?:(?:small|medium|large|huge|massive|big|gigantic|"
    r"enormous|very large)\s+breasts))$"
)


def _as_text(value: Any) -> str:
    """Coerce a value to a stripped string."""
    if value is None:
        return ""
    return str(value).strip()


def _normalize_token(token: str) -> str:
    """Normalize a prompt token for matching."""
    return re.sub(r"\s+", " ", _as_text(token).lower().replace("_", " ").replace("-", " "))


def _split_tokens(text: str) -> list[str]:
    """Split a comma-separated prompt fragment into tokens."""
    return [part.strip() for part in _as_text(text).split(",") if part.strip()]


def _join_tokens(tokens: list[str]) -> str:
    """Join prompt tokens with comma separation."""
    return ", ".join(token for token in tokens if token)


def _choice(value: Any, allowed: tuple[str, ...] | list[str] | dict[str, str]) -> str:
    """Return a normalized dropdown value."""
    text = _as_text(value).lower()
    names = allowed.keys() if isinstance(allowed, dict) else allowed
    if text in {str(item).lower() for item in names}:
        return text
    return PASSTHROUGH


def _is_eye_color_token(token: str) -> bool:
    """Return True when a token is an eye-color phrase."""
    return bool(_EYE_COLOR_RE.match(_normalize_token(token)))


def _is_hair_length_token(token: str) -> bool:
    """Return True when a token describes hair length."""
    return bool(_HAIR_LENGTH_RE.match(_normalize_token(token))) or bool(_mixed_length_color(token))


def _is_hair_style_token(token: str) -> bool:
    """Return True when a token describes hair style or texture."""
    normalized = _normalize_token(token)
    return any(pattern.match(normalized) for pattern in _HAIR_STYLE_RES)


def _is_bangs_token(token: str) -> bool:
    """Return True when a token describes bangs or a related fringe style."""
    normalized = _normalize_token(token)
    return "bangs" in normalized or normalized in _BANGS_EXACT


def _mixed_length_color(token: str) -> tuple[str, str] | None:
    """Return length and color from mixed tokens such as 'long brown hair'."""
    match = _MIXED_LENGTH_COLOR_RE.match(_normalize_token(token))
    if not match:
        return None
    color = match.group("color").strip()
    if not color or _is_hair_style_token(f"{color} hair") or _is_bangs_token(token):
        return None
    return match.group("length"), color


def _is_hair_color_token(token: str) -> bool:
    """Return True when a token describes hair color."""
    if _mixed_length_color(token):
        return True
    normalized = _normalize_token(token)
    if not normalized.endswith(" hair"):
        return False
    if _is_hair_length_token(token) or _is_hair_style_token(token) or _is_bangs_token(token):
        return False
    if normalized in {BEAUTIFULLY_STYLED_HAIR, "shiny hair", "hair"}:
        return False
    color = normalized[: -len(" hair")].strip()
    return bool(color) and color not in {"very long", "absurdly long"}


def _is_skin_tone_token(token: str) -> bool:
    """Return True when a token describes skin tone rather than makeup or extras."""
    return _normalize_token(token) in _SKIN_TONE_EXACT


def _is_breast_token(token: str) -> bool:
    """Return True when a token describes breast size."""
    return bool(_BREAST_RE.match(_normalize_token(token)))


def _patch_tokens(
    text: str,
    *,
    drop: Callable[[str], bool] | None = None,
    additions: list[str] | None = None,
) -> str:
    """Drop matching tokens, then prepend unique additions."""
    kept = [token for token in _split_tokens(text) if drop is None or not drop(token)]
    result: list[str] = []
    seen: set[str] = set()
    for token in [*(additions or []), *kept]:
        key = _normalize_token(token)
        if not key or key in seen:
            continue
        seen.add(key)
        result.append(token)
    return _join_tokens(result)


def _ensure_mapping(card: dict[str, Any], key: str) -> dict[str, Any]:
    """Return a nested mapping on a card, creating it when missing."""
    value = card.get(key)
    if isinstance(value, dict):
        return value
    nested = copy.deepcopy(CHARACTER_CARD_TEMPLATE[key])
    card[key] = nested
    return nested


def apply_character_trait_overrides(
    character_card: dict[str, Any] | None,
    *,
    eyes: str = PASSTHROUGH,
    skin: str = PASSTHROUGH,
    hair_color: str = PASSTHROUGH,
    hair_length: str = PASSTHROUGH,
    hair_style: str = PASSTHROUGH,
    bangs: str = PASSTHROUGH,
    beautifully_styled_hair: bool = False,
    breast_size: str = PASSTHROUGH,
) -> dict[str, Any]:
    """Copy a character card and apply optional trait overrides."""
    card = (
        _apply_defaults(CHARACTER_CARD_TEMPLATE, character_card)
        if isinstance(character_card, dict)
        else empty_character_card()
    )
    traits = _ensure_mapping(card, "traits")
    body = _ensure_mapping(card, "body")

    eye_choice = _choice(eyes, EYE_COLORS)
    if eye_choice != PASSTHROUGH:
        traits["eyes"] = _patch_tokens(
            _as_text(traits.get("eyes")),
            drop=_is_eye_color_token,
            additions=[f"{eye_choice} eyes"],
        )

    skin_choice = _choice(skin, SKIN_OPTIONS)
    if skin_choice != PASSTHROUGH:
        additions: list[str] = []
        if skin_choice != "skip":
            phrase = SKIN_OPTIONS[skin_choice]
            if phrase:
                additions = [phrase]
        traits["skin"] = _patch_tokens(
            _as_text(traits.get("skin")),
            drop=_is_skin_tone_token,
            additions=additions,
        )

    hair_text = _as_text(traits.get("hair"))
    color_choice = _choice(hair_color, HAIR_COLORS)
    length_choice = _choice(hair_length, (*HAIR_LENGTHS, NONE))
    style_choice = _choice(hair_style, HAIR_STYLES)
    bangs_choice = _choice(bangs, (NONE, *HAIR_BANGS))
    hair_changed = any(
        choice != PASSTHROUGH
        for choice in (color_choice, length_choice, style_choice, bangs_choice)
    ) or bool(beautifully_styled_hair)
    if hair_changed:
        additions: list[str] = []
        drop_checks: list[Callable[[str], bool]] = []
        if color_choice != PASSTHROUGH:
            additions.append(f"{color_choice} hair")
            drop_checks.append(_is_hair_color_token)
        if length_choice == NONE:
            drop_checks.append(_is_hair_length_token)
        elif length_choice != PASSTHROUGH:
            additions.append(f"{length_choice} hair")
            drop_checks.append(_is_hair_length_token)
        if style_choice != PASSTHROUGH:
            additions.append(HAIR_STYLES[style_choice])
            drop_checks.append(_is_hair_style_token)
        if bangs_choice == NONE:
            drop_checks.append(_is_bangs_token)
        elif bangs_choice != PASSTHROUGH:
            additions.append(bangs_choice)
            drop_checks.append(_is_bangs_token)
        if beautifully_styled_hair:
            additions.append(BEAUTIFULLY_STYLED_HAIR)

        rewritten: list[str] = []
        for token in _split_tokens(hair_text):
            mixed = _mixed_length_color(token)
            if mixed and (color_choice != PASSTHROUGH or length_choice != PASSTHROUGH):
                length_text, color_text = mixed
                keep_length = length_choice == PASSTHROUGH
                keep_color = color_choice == PASSTHROUGH
                if keep_length and keep_color:
                    rewritten.append(token)
                elif keep_length:
                    rewritten.append(f"{length_text} hair")
                elif keep_color:
                    rewritten.append(f"{color_text} hair")
                continue
            rewritten.append(token)
        hair_text = _join_tokens(rewritten)

        def drop_hair(token: str) -> bool:
            return any(check(token) for check in drop_checks)

        traits["hair"] = _patch_tokens(
            hair_text,
            drop=drop_hair if drop_checks else None,
            additions=additions,
        )

    breast_choice = _choice(breast_size, BREAST_SIZES)
    if breast_choice != PASSTHROUGH:
        body["front"] = _patch_tokens(
            _as_text(body.get("front")),
            drop=_is_breast_token,
            additions=[f"{breast_choice} breasts"],
        )
    return card


class OverrideCharacterTraits:
    """Override selected appearance traits on a loaded character card."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "character_card": ("CHARACTER_CARD",),
                "eyes": (
                    EYE_CHOICES,
                    {
                        "default": PASSTHROUGH,
                        "tooltip": "Replace the character eye color. Passthrough keeps the card value.",
                    },
                ),
                "skin": (
                    SKIN_CHOICES,
                    {
                        "default": PASSTHROUGH,
                        "tooltip": "Replace skin tone while keeping makeup and other skin extras.",
                    },
                ),
                "hair_color": (
                    HAIR_COLOR_CHOICES,
                    {
                        "default": PASSTHROUGH,
                        "tooltip": "Replace hair color while keeping other hair details.",
                    },
                ),
                "hair_length": (
                    HAIR_LENGTH_CHOICES,
                    {
                        "default": PASSTHROUGH,
                        "tooltip": "Replace hair length. None removes length tags such as long hair.",
                    },
                ),
                "hair_style": (
                    HAIR_STYLE_CHOICES,
                    {
                        "default": PASSTHROUGH,
                        "tooltip": "Replace hair style or texture while keeping other hair details.",
                    },
                ),
                "bangs": (
                    HAIR_BANGS_CHOICES,
                    {
                        "default": PASSTHROUGH,
                        "tooltip": "Replace bangs. None removes bangs tags.",
                    },
                ),
                "beautifully_styled_hair": (
                    "BOOLEAN",
                    {
                        "default": False,
                        "tooltip": "When enabled, add beautifully styled hair.",
                    },
                ),
                "breast_size": (
                    BREAST_CHOICES,
                    {
                        "default": PASSTHROUGH,
                        "tooltip": "Replace breast size on body.front while keeping other front details.",
                    },
                ),
            },
        }

    RETURN_TYPES = ("CHARACTER_CARD",)
    RETURN_NAMES = ("card",)
    FUNCTION = "override"
    CATEGORY = "ArtsyStages/Cards"

    def override(
        self,
        character_card: dict[str, Any],
        eyes: str = PASSTHROUGH,
        skin: str = PASSTHROUGH,
        hair_color: str = PASSTHROUGH,
        hair_length: str = PASSTHROUGH,
        hair_style: str = PASSTHROUGH,
        bangs: str = PASSTHROUGH,
        beautifully_styled_hair: bool = False,
        breast_size: str = PASSTHROUGH,
    ) -> tuple[dict[str, Any]]:
        overridden = apply_character_trait_overrides(
            character_card,
            eyes=eyes,
            skin=skin,
            hair_color=hair_color,
            hair_length=hair_length,
            hair_style=hair_style,
            bangs=bangs,
            beautifully_styled_hair=beautifully_styled_hair,
            breast_size=breast_size,
        )
        return (overridden,)

    @classmethod
    def IS_CHANGED(
        cls,
        character_card: dict[str, Any],
        eyes: str = PASSTHROUGH,
        skin: str = PASSTHROUGH,
        hair_color: str = PASSTHROUGH,
        hair_length: str = PASSTHROUGH,
        hair_style: str = PASSTHROUGH,
        bangs: str = PASSTHROUGH,
        beautifully_styled_hair: bool = False,
        breast_size: str = PASSTHROUGH,
    ) -> str:
        return ":".join(
            [
                _as_text(eyes),
                _as_text(skin),
                _as_text(hair_color),
                _as_text(hair_length),
                _as_text(hair_style),
                _as_text(bangs),
                str(bool(beautifully_styled_hair)),
                _as_text(breast_size),
            ]
        )


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_OverrideCharacterTraits": OverrideCharacterTraits,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_OverrideCharacterTraits": "Override Character Traits",
}
