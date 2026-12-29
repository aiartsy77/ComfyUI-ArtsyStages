"""Build Outfit node: compose workflow-neutral outfit YAML from catalog dropdowns."""

from __future__ import annotations

from typing import Any

import yaml

COLORS: tuple[str, ...] = (
    "black",
    "white",
    "red",
    "pink",
    "blue",
    "light_blue",
    "navy",
    "green",
    "purple",
    "electric_purple",
    "magenta",
    "teal",
    "cyan",
    "gold",
    "silver",
    "brown",
    "beige",
    "grey",
    "orange",
    "yellow",
    "none",
    "match_outfit",
)

FABRICS: tuple[str, ...] = (
    "none",
    "cotton",
    "silk",
    "satin",
    "lace",
    "leather",
    "denim",
    "wool",
    "knit",
    "velvet",
    "mesh",
    "latex",
    "sheer",
    "sequin",
)

HOSIERY_TYPES: tuple[str, ...] = (
    "none",
    "pantyhose",
    "sheer_pantyhose",
    "thighhighs",
    "stockings",
    "knee_socks",
    "ankle_socks",
    "leggings",
    "ankle_warmers",
)

FOOTWEAR_FEMALE: tuple[str, ...] = (
    "none",
    "heels",
    "high_heels",
    "platform_heels",
    "boots",
    "knee_boots",
    "sneakers",
    "sandals",
    "flats",
    "loafers",
    "dress_shoes",
)

FOOTWEAR_MALE: tuple[str, ...] = (
    "none",
    "boots",
    "knee_boots",
    "sneakers",
    "sandals",
    "loafers",
    "dress_shoes",
)

HEADWEAR_FEMALE: tuple[str, ...] = (
    "none",
    "tiara",
    "crown",
    "cowboy_hat",
    "baseball_cap",
    "stewardess_cap",
    "police_cap",
    "military_cap",
    "sailor_hat",
    "beret",
    "sun_hat",
    "beanie",
    "headband",
    "hair_ribbon",
    "maid_headband",
    "hood_up",
    "sunglasses_on_head",
)

HEADWEAR_MALE: tuple[str, ...] = (
    "none",
    "crown",
    "cowboy_hat",
    "baseball_cap",
    "stewardess_cap",
    "police_cap",
    "military_cap",
    "sailor_hat",
    "beret",
    "sun_hat",
    "beanie",
    "headband",
    "hair_ribbon",
    "hood_up",
    "sunglasses_on_head",
)

JEWELRY_EARRINGS: tuple[str, ...] = (
    "none",
    "stud_earrings",
    "hoop_earrings",
    "small_hoops",
    "drop_earrings",
    "dangle_earrings",
    "pearl_earrings",
    "chandelier_earrings",
    "ear_cuff",
)

JEWELRY_NECKLACE: tuple[str, ...] = (
    "none",
    "choker",
    "pendant_necklace",
    "chain_necklace",
    "pearl_necklace",
    "layered_necklace",
    "statement_necklace",
    "lariat_necklace",
)

JEWELRY_WRIST: tuple[str, ...] = (
    "none",
    "bracelet",
    "bangle",
    "wristband",
    "cuff_bracelet",
    "beaded_bracelet",
    "tennis_bracelet",
    "leather_wristband",
)

ONE_PIECE_FEMALE: tuple[str, ...] = (
    "none",
    "dress",
    "mini_dress",
    "midi_dress",
    "maxi_dress",
    "gown",
    "princess_dress",
    "ball_gown",
    "frilled_dress",
    "idol_dress",
    "magical_girl_dress",
    "summer_dress",
    "leotard",
    "high_leg_leotard",
    "bodysuit",
    "swimsuit",
    "one_piece_swimsuit",
    "romper",
    "jumpsuit",
    "robe",
    "negligee_dress",
)

ONE_PIECE_MALE: tuple[str, ...] = ("none", "shirt", "robe", "jumpsuit", "wetsuit")

# Saved graphs may still use sundress for the summer dress entry.
GARMENT_ALIASES: dict[str, str] = {
    "sundress": "summer_dress",
}
ONE_PIECE_FEMALE_WIDGETS: tuple[str, ...] = ONE_PIECE_FEMALE + tuple(GARMENT_ALIASES)

JACKETS_FEMALE: tuple[str, ...] = (
    "none",
    "blazer",
    "suit_jacket",
    "jacket",
    "military_jacket",
    "police_jacket",
    "cardigan",
    "coat",
    "denim_jacket",
    "leather_jacket",
)

JACKETS_MALE: tuple[str, ...] = ("none", "jacket", "blazer", "coat")

TOPS_FEMALE: tuple[str, ...] = (
    "none",
    "t_shirt",
    "blouse",
    "shirt",
    "uniform_blouse",
    "sailor_collar_top",
    "crop_top",
    "tank_top",
    "camisole",
    "sweater",
    "hoodie",
    "tube_top",
    "sports_bra",
)

TOPS_MALE: tuple[str, ...] = ("none", "t_shirt", "shirt", "hoodie", "sweater")

BOTTOMS_FEMALE: tuple[str, ...] = (
    "none",
    "skirt",
    "mini_skirt",
    "pleated_skirt",
    "pencil_skirt",
    "jeans",
    "trousers",
    "dress_pants",
    "shorts",
    "bike_shorts",
)

BOTTOMS_MALE: tuple[str, ...] = ("none", "jeans", "trousers", "shorts", "dress_pants")

NECKWEAR: tuple[str, ...] = ("none", "neckerchief", "ribbon", "tie")

SET_KINDS_FEMALE: tuple[str, ...] = (
    "bikini",
    "lingerie",
    "cheerleader",
    "school_uniform",
    "service_uniform",
    "idol",
    "magical_girl",
)

BIKINI_STYLES: tuple[str, ...] = ("classic", "sport", "string")

BIKINI_TOP: tuple[str, ...] = ("none", "bikini_top", "triangle_top", "bandeau_top")
BIKINI_BOTTOM: tuple[str, ...] = ("none", "bikini_bottom", "string_bottom", "high_waist_bottom")
BIKINI_COVER_UP: tuple[str, ...] = ("none", "sarong", "cover_up", "beach_robe")

LINGERIE_BRA: tuple[str, ...] = ("none", "bra", "lace_bra", "sports_bra", "bralette")
LINGERIE_BOTTOM: tuple[str, ...] = ("none", "panties", "thong", "boyshorts", "garter_belt")
LINGERIE_ROBE: tuple[str, ...] = ("none", "robe", "sheer_robe", "silk_robe")

CHEERLEADER_TOP: tuple[str, ...] = ("none", "crop_top", "cheerleader_top", "sports_bra")
CHEERLEADER_SKIRT: tuple[str, ...] = ("none", "pleated_skirt", "mini_skirt", "cheerleader_skirt")
CHEERLEADER_JACKET: tuple[str, ...] = ("none", "jacket", "track_jacket", "varsity_jacket")

SCHOOL_STYLES: tuple[str, ...] = ("serafuku", "blazer")
SERVICE_STYLES: tuple[str, ...] = ("military", "police", "stewardess")
IDOL_LAYOUTS: tuple[str, ...] = ("dress", "top_skirt")

IDOL_DRESS: tuple[str, ...] = ("none", "idol_dress", "mini_dress", "frilled_dress")
IDOL_TOP: tuple[str, ...] = ("none", "crop_top", "tube_top", "blouse", "idol_top")
IDOL_SKIRT: tuple[str, ...] = ("none", "mini_skirt", "pleated_skirt", "idol_skirt")
IDOL_JACKET: tuple[str, ...] = ("none", "jacket", "blazer", "cardigan")

MAGICAL_GIRL_DRESS: tuple[str, ...] = ("none", "magical_girl_dress", "frilled_dress", "princess_dress")

GENDERS: tuple[str, ...] = ("female", "male")
MODES_FEMALE: tuple[str, ...] = ("one_piece", "separates", "set")
MODES_MALE: tuple[str, ...] = ("one_piece", "separates")

PIECE_SUFFIXES: tuple[str, ...] = ("garment", "color", "fabric")

ACCESSORY_PIECES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("footwear", FOOTWEAR_FEMALE),
    ("headwear", HEADWEAR_FEMALE),
    ("hosiery", HOSIERY_TYPES),
)

JEWELRY_SLOTS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("earrings", JEWELRY_EARRINGS),
    ("necklace", JEWELRY_NECKLACE),
    ("wrist", JEWELRY_WRIST),
)

ONE_PIECE_PIECES: tuple[str, ...] = ("one_piece", "outerwear")
SEPARATES_PIECES: tuple[str, ...] = ("jacket", "top", "bottoms")

SET_BIKINI_PIECES: tuple[str, ...] = ("top", "bottom", "cover_up")
SET_LINGERIE_PIECES: tuple[str, ...] = ("bra", "bottom", "robe")
SET_CHEERLEADER_PIECES: tuple[str, ...] = ("top", "skirt", "jacket")
SET_SCHOOL_PIECES: tuple[str, ...] = ("top", "bottoms", "neckwear", "blazer")
SET_SERVICE_PIECES: tuple[str, ...] = ("jacket", "top", "bottoms")
SET_IDOL_PIECES: tuple[str, ...] = ("dress", "top", "skirt", "jacket")
SET_MAGICAL_GIRL_PIECES: tuple[str, ...] = ("dress",)


def _as_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _canonical_garment(value: Any) -> str:
    text = _as_text(value)
    return GARMENT_ALIASES.get(text, text)


def _choice(value: Any, allowed: tuple[str, ...] | list[str], default: str) -> str:
    text = _as_text(value)
    if text in allowed:
        return text
    return default


def _combo(choices: tuple[str, ...], default: str) -> tuple[list[str], dict[str, str]]:
    return (list(choices), {"default": default})


def _piece_widgets(
    target: dict[str, Any],
    prefix: str,
    garments: tuple[str, ...],
    *,
    garment_default: str = "none",
    color_default: str = "none",
) -> None:
    target[f"{prefix}_garment"] = _combo(garments, garment_default)
    target[f"{prefix}_color"] = _combo(COLORS, color_default)
    target[f"{prefix}_fabric"] = _combo(FABRICS, "none")


def _accessory_widgets(target: dict[str, Any], prefix: str, types: tuple[str, ...]) -> None:
    target[f"{prefix}_type"] = _combo(types, "none")
    target[f"{prefix}_color"] = _combo(COLORS, "none")


def _jewelry_widgets(target: dict[str, Any]) -> None:
    for slot, types in JEWELRY_SLOTS:
        target[f"{slot}_type"] = _combo(types, "none")
        target[f"{slot}_color"] = _combo(COLORS, "none")


def _build_input_widgets() -> dict[str, Any]:
    required: dict[str, Any] = {
        "gender": _combo(GENDERS, "female"),
        "mode": _combo(MODES_FEMALE, "separates"),
    }
    _piece_widgets(required, "one_piece", ONE_PIECE_FEMALE_WIDGETS, garment_default="dress", color_default="white")
    _piece_widgets(required, "top", TOPS_FEMALE, garment_default="blouse", color_default="white")
    _piece_widgets(required, "bottoms", BOTTOMS_FEMALE, garment_default="pleated_skirt", color_default="navy")
    required["set_kind"] = _combo(SET_KINDS_FEMALE, "school_uniform")
    required["set_shared_color"] = _combo(COLORS, "navy")
    required["set_bikini_style"] = _combo(BIKINI_STYLES, "classic")
    _piece_widgets(required, "set_bikini_top", BIKINI_TOP, color_default="match_outfit")
    _piece_widgets(required, "set_bikini_bottom", BIKINI_BOTTOM, color_default="match_outfit")
    _piece_widgets(required, "set_lingerie_bra", LINGERIE_BRA, color_default="match_outfit")
    _piece_widgets(required, "set_lingerie_bottom", LINGERIE_BOTTOM, color_default="match_outfit")
    _piece_widgets(required, "set_cheerleader_top", CHEERLEADER_TOP, color_default="match_outfit")
    _piece_widgets(required, "set_cheerleader_skirt", CHEERLEADER_SKIRT, color_default="match_outfit")
    required["set_school_style"] = _combo(SCHOOL_STYLES, "serafuku")
    _piece_widgets(required, "set_school_top", TOPS_FEMALE, garment_default="sailor_collar_top", color_default="white")
    _piece_widgets(required, "set_school_bottoms", BOTTOMS_FEMALE, garment_default="pleated_skirt")
    _piece_widgets(required, "set_school_neckwear", NECKWEAR, garment_default="neckerchief", color_default="red")
    required["set_service_style"] = _combo(SERVICE_STYLES, "military")
    _piece_widgets(required, "set_service_top", TOPS_FEMALE, garment_default="shirt")
    _piece_widgets(required, "set_service_bottoms", BOTTOMS_FEMALE, garment_default="trousers")
    required["set_idol_layout"] = _combo(IDOL_LAYOUTS, "dress")
    _piece_widgets(required, "set_idol_dress", IDOL_DRESS, garment_default="idol_dress", color_default="match_outfit")
    _piece_widgets(required, "set_idol_top", IDOL_TOP, color_default="match_outfit")
    _piece_widgets(required, "set_idol_skirt", IDOL_SKIRT, color_default="match_outfit")
    _piece_widgets(
        required,
        "set_magical_girl_dress",
        MAGICAL_GIRL_DRESS,
        garment_default="magical_girl_dress",
        color_default="match_outfit",
    )
    _piece_widgets(required, "jacket", JACKETS_FEMALE)
    _piece_widgets(required, "outerwear", JACKETS_FEMALE)
    _piece_widgets(required, "set_bikini_cover_up", BIKINI_COVER_UP)
    _piece_widgets(required, "set_lingerie_robe", LINGERIE_ROBE)
    _piece_widgets(required, "set_cheerleader_jacket", CHEERLEADER_JACKET)
    _piece_widgets(required, "set_school_blazer", JACKETS_FEMALE, garment_default="blazer")
    _piece_widgets(required, "set_service_jacket", JACKETS_FEMALE, garment_default="military_jacket")
    _piece_widgets(required, "set_idol_jacket", IDOL_JACKET)
    _accessory_widgets(required, "hosiery", HOSIERY_TYPES)
    _accessory_widgets(required, "footwear", FOOTWEAR_FEMALE)
    _accessory_widgets(required, "headwear", HEADWEAR_FEMALE)
    _jewelry_widgets(required)
    return required


def _effective_mode(gender: str, mode: str) -> str:
    chosen = _choice(mode, MODES_FEMALE + MODES_MALE, "separates")
    if gender == "male" and chosen == "set":
        return "separates"
    return chosen


def _piece_block(values: dict[str, Any], prefix: str) -> dict[str, str]:
    garment = _canonical_garment(values.get(f"{prefix}_garment")) or "none"
    return {
        "garment": garment,
        "color": _choice(values.get(f"{prefix}_color"), COLORS, "none"),
        "fabric": _choice(values.get(f"{prefix}_fabric"), FABRICS, "none"),
    }


def _serialize_school_uniform(values: dict[str, Any]) -> dict[str, Any]:
    style = _choice(values.get("set_school_style"), SCHOOL_STYLES, "serafuku")
    block: dict[str, Any] = {
        "style": style,
        "top": _piece_block(values, "set_school_top"),
        "bottoms": _piece_block(values, "set_school_bottoms"),
        "neckwear": _piece_block(values, "set_school_neckwear"),
    }
    if style == "blazer":
        block["blazer"] = _piece_block(values, "set_school_blazer")
    return block


def _serialize_service_uniform(values: dict[str, Any]) -> dict[str, Any]:
    style = _choice(values.get("set_service_style"), SERVICE_STYLES, "military")
    block: dict[str, Any] = {"style": style}
    if style in ("military", "police"):
        block["jacket"] = _piece_block(values, "set_service_jacket")
    block["top"] = _piece_block(values, "set_service_top")
    block["bottoms"] = _piece_block(values, "set_service_bottoms")
    return block


def _serialize_idol(values: dict[str, Any]) -> dict[str, Any]:
    layout = _choice(values.get("set_idol_layout"), IDOL_LAYOUTS, "dress")
    block: dict[str, Any] = {"layout": layout}
    if layout == "dress":
        block["dress"] = _piece_block(values, "set_idol_dress")
    else:
        block["top"] = _piece_block(values, "set_idol_top")
        block["skirt"] = _piece_block(values, "set_idol_skirt")
    jacket = _piece_block(values, "set_idol_jacket")
    if jacket["garment"] != "none":
        block["jacket"] = jacket
    return block


def _serialize_set_block(values: dict[str, Any]) -> dict[str, Any]:
    kind = _choice(values.get("set_kind"), SET_KINDS_FEMALE, "school_uniform")
    block: dict[str, Any] = {
        "kind": kind,
        "shared_color": _choice(values.get("set_shared_color"), COLORS, "navy"),
    }
    if kind == "bikini":
        block["bikini"] = {
            "style": _choice(values.get("set_bikini_style"), BIKINI_STYLES, "classic"),
            "top": _piece_block(values, "set_bikini_top"),
            "bottom": _piece_block(values, "set_bikini_bottom"),
            "cover_up": _piece_block(values, "set_bikini_cover_up"),
        }
    elif kind == "lingerie":
        block["lingerie"] = {
            "bra": _piece_block(values, "set_lingerie_bra"),
            "bottom": _piece_block(values, "set_lingerie_bottom"),
            "robe": _piece_block(values, "set_lingerie_robe"),
        }
    elif kind == "cheerleader":
        block["cheerleader"] = {
            "top": _piece_block(values, "set_cheerleader_top"),
            "skirt": _piece_block(values, "set_cheerleader_skirt"),
            "jacket": _piece_block(values, "set_cheerleader_jacket"),
        }
    elif kind == "school_uniform":
        block["school_uniform"] = _serialize_school_uniform(values)
    elif kind == "service_uniform":
        block["service_uniform"] = _serialize_service_uniform(values)
    elif kind == "idol":
        block["idol"] = _serialize_idol(values)
    elif kind == "magical_girl":
        block["magical_girl"] = {"dress": _piece_block(values, "set_magical_girl_dress")}
    return block


def serialize_outfit(values: dict[str, Any]) -> dict[str, Any]:
    """Map widget values to the nested outfit dict (pre-YAML)."""
    gender = _choice(values.get("gender"), GENDERS, "female")
    mode = _effective_mode(gender, _as_text(values.get("mode")))
    footwear_types = FOOTWEAR_MALE if gender == "male" else FOOTWEAR_FEMALE
    headwear_types = HEADWEAR_MALE if gender == "male" else HEADWEAR_FEMALE
    out: dict[str, Any] = {
        "gender": gender,
        "mode": mode,
        "footwear": {
            "type": _choice(values.get("footwear_type"), footwear_types, "none"),
            "color": _choice(values.get("footwear_color"), COLORS, "none"),
        },
        "headwear": {
            "type": _choice(values.get("headwear_type"), headwear_types, "none"),
            "color": _choice(values.get("headwear_color"), COLORS, "none"),
        },
        "hosiery": {
            "type": _choice(values.get("hosiery_type"), HOSIERY_TYPES, "none"),
            "color": _choice(values.get("hosiery_color"), COLORS, "none"),
        },
        "jewelry": {
            slot: {
                "type": _choice(values.get(f"{slot}_type"), types, "none"),
                "color": _choice(values.get(f"{slot}_color"), COLORS, "none"),
            }
            for slot, types in JEWELRY_SLOTS
        },
    }
    if mode == "one_piece":
        out["one_piece"] = _piece_block(values, "one_piece")
        out["outerwear"] = _piece_block(values, "outerwear")
    elif mode == "separates":
        out["jacket"] = _piece_block(values, "jacket")
        out["top"] = _piece_block(values, "top")
        out["bottoms"] = _piece_block(values, "bottoms")
    elif mode == "set":
        out["set"] = _serialize_set_block(values)
    return out


def outfit_yaml_from_values(values: dict[str, Any]) -> str:
    """Return YAML text for the current outfit widget state."""
    payload = serialize_outfit(values)
    return yaml.dump(payload, sort_keys=False, allow_unicode=True).strip()


class BuildOutfit:
    """Compose an outfit YAML document from catalog dropdowns."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {"required": _build_input_widgets()}

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("yaml",)
    FUNCTION = "build"
    CATEGORY = "ArtsyStages/Scene"

    def build(self, **kwargs: Any) -> tuple[str]:
        return (outfit_yaml_from_values(kwargs),)

    @classmethod
    def IS_CHANGED(cls, **kwargs: Any) -> str:
        return outfit_yaml_from_values(kwargs)


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_BuildOutfit": BuildOutfit,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_BuildOutfit": "Build Outfit",
}