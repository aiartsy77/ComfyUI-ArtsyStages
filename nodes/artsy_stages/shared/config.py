"""Pack configuration and card-directory path resolution."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import yaml

PACK_ROOT = Path(__file__).resolve().parents[3]
CONFIG_PATH = PACK_ROOT / "config.yaml"
ILLUSTRIOUS_TEMPLATE_DIR = PACK_ROOT / "templates" / "illustrious"
GENERIC_TEMPLATE_DIR = PACK_ROOT / "templates" / "generic"
CHECKPOINT_TEMPLATE_DIR = PACK_ROOT / "templates" / "checkpoints"

DEFAULT_CONFIG: dict[str, Any] = {
    "paths": {
        "character_cards": "/data/cards/illustrious/characters",
        "archetype_cards": "/data/cards/illustrious/archetypes",
        "clothing_cards": "/data/cards/illustrious/clothing",
        "location_cards": "/data/cards/illustrious/locations",
        "perspective_cards": "/data/cards/illustrious/perspectives",
        "expression_cards": "/data/cards/illustrious/expressions",
        "pose_cards": "/data/cards/illustrious/poses",
        "generic_pose_cards": "/data/cards/generic/poses",
        "generic_perspective_cards": "/data/cards/generic/perspectives",
        "generic_expression_cards": "/data/cards/generic/expressions",
        "base_prompt_cards": "/data/cards/illustrious/base_prompts",
        "style_prompt_cards": "/data/cards/illustrious/style_prompts",
        "extra_cards": "/data/cards/illustrious/extras",
        "substrate_cards": "/data/cards/illustrious/substrates",
        "style_cards": "/data/cards/illustrious/styles",
        "upscale_prompt_cards": "/data/cards/upscale",
        "checkpoint_cards": "/data/cards/krea2/checkpoints",
        "krea2_base_prompt_cards": "/data/cards/krea2/base_prompts",
        "krea2_style_prompt_cards": "/data/cards/krea2/style_prompts",
        "krea2_style_cards": "/data/cards/krea2/styles",
        "krea2_location_cards": "/data/cards/krea2/locations",
        "krea2_character_cards": "/data/cards/krea2/characters",
        "minimax_h3_image_checkpoint_cards": "/data/cards/minimax_h3_image/checkpoints",
        "minimax_h3_image_base_prompt_cards": "/data/cards/minimax_h3_image/base_prompts",
        "minimax_h3_image_style_prompt_cards": "/data/cards/minimax_h3_image/style_prompts",
        "minimax_h3_image_style_cards": "/data/cards/minimax_h3_image/styles",
        "minimax_h3_image_character_cards": "/data/cards/minimax_h3_image/characters",
        "voice_cards": "/data/cards/voices",
        "openpose": "",
        "source_root": "/data/source_audio",
    },
    "checkpoint_defaults": {
        "krea_2": {
            "loader": "krea2",
            "text_encoder": "qwen3vl_4b_fp8_scaled.safetensors",
            "vae": "qwen_image_vae.safetensors",
        },
        "minimax_h3_image": {
            "loader": "minimax_h3",
            "text_encoder": "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors",
            "vae": "minimax_h3_image_vae_fp16.safetensors",
        },
    },
    "save_illustrious": {
        "gallery_root": "D:/ai_galleries3/illustrious",
        "default_mode": "collection",
        "max_path": 240,
        "modes": {
            "collection": {
                "path": "{character}/{look}/{clothing}",
                "filename": "{seed}{recipe}",
            },
            "character": {
                "path": "{character}",
                "filename": "{look_w}_{clothing_w}_{seed}{recipe}",
            },
            "catalog": {
                "path": "{look}",
                "filename": "{character_w}_{clothing_w}_{seed}{recipe}",
            },
            "explore": {
                "path": "{group}",
                "filename": "{character_w}_{look_w}_{clothing_w}_{seed}{recipe}",
            },
            "wardrobe": {
                "path": "{character}/{look}",
                "filename": "{clothing_w}_{seed}{recipe}",
            },
            "project": {
                "path": "{project}",
                "filename": "{character_w}_{look_w}_{clothing_w}_{seed}{recipe}",
            },
        },
    },
    "style_lora_picker": {
        "quick_filter_tags": ["pit", "milkfactory", "murakami"],
    },
    "character_card_picker": {
        "quick_filter_tags": [
            "resident_evil",
            "final_fantasy",
            "taimanin",
            "tomb_raider",
            "disney",
            "kuroinu",
            "street_fighter",
            "kangoku",
        ],
    },
    "save_krea2": {
        "gallery_root": "D:/ai_galleries3/krea2",
        "default_mode": "character",
        "max_path": 240,
        "modes": {
            "collection": {
                "path": "{character}/{tag}",
                "filename": "{tag}_{seed}",
            },
            "character": {
                "path": "{character}",
                "filename": "{tag}_{seed}",
            },
            "catalog": {
                "path": "{tag}",
                "filename": "{character}_{tag}_{seed}",
            },
            "explore": {
                "path": "",
                "filename": "{character}_{tag}_{seed}",
            },
        },
    },
    "save_minimax_h3_image": {
        "gallery_root": "D:/ai_galleries3/minimax_h3_image",
        "default_mode": "default",
        "max_path": 240,
        "modes": {
            "default": {
                "path": "",
                "filename": "{seed}",
            },
            "project": {
                "path": "{project}",
                "filename": "{seed}",
            },
            "prompt": {
                "path": "",
                "filename": "{prompt_key}_{seed}",
            },
            "collection": {
                "path": "{character}/{tag}",
                "filename": "{tag}_{seed}",
            },
            "character": {
                "path": "{character}",
                "filename": "{tag}_{seed}",
            },
            "catalog": {
                "path": "{tag}",
                "filename": "{character}_{tag}_{seed}",
            },
            "explore": {
                "path": "",
                "filename": "{character}_{tag}_{seed}",
            },
        },
    },
    "save_moss": {
        "gallery_root": "D:/ai_galleries3/moss",
        "default_mode": "default",
        "max_path": 240,
        "modes": {
            "default": {
                "path": "",
                "filename": "{seed}",
            },
        },
    },
}

SAVE_PROFILE_ILLUSTRIOUS = "illustrious"
SAVE_PROFILE_KREA2 = "krea2"
SAVE_PROFILE_MINIMAX_H3_IMAGE = "minimax_h3_image"

SAVE_PROFILE_ALIASES: dict[str, str] = {
    "minimax_h3": "minimax_h3_image",
    "krea_2": "krea2",
}


def normalize_save_profile(profile: str) -> str:
    """Map legacy profile slugs to the canonical save profile name."""
    text = (profile or "").strip().lower().replace("-", "_")
    if text in {"", "save", "illustrious", "save_illustrious"}:
        return SAVE_PROFILE_ILLUSTRIOUS
    if text.startswith("save_"):
        text = text[5:]
    return SAVE_PROFILE_ALIASES.get(text, text)


def _deep_merge(defaults: dict[str, Any], loaded: Any) -> dict[str, Any]:
    """Overlay loaded mapping onto defaults without dropping unknown keys."""
    result = copy.deepcopy(defaults)
    if not isinstance(loaded, dict):
        return result
    for key, value in loaded.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = copy.deepcopy(value)
    return result


def load_config() -> dict[str, Any]:
    """Load config.yaml, filling missing keys from defaults."""
    if not CONFIG_PATH.is_file():
        return copy.deepcopy(DEFAULT_CONFIG)
    with CONFIG_PATH.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    return _deep_merge(DEFAULT_CONFIG, data if data is not None else {})


def _legacy_pack_relative(relative: str) -> str | None:
    """Map new default data/ paths to former pack-root folders when present on disk."""
    norm = relative.replace("\\", "/").strip("/")
    if norm.startswith("data/cards/"):
        return "cards/" + norm[len("data/cards/") :]
    if norm == "data/source_audio":
        return "sources"
    if norm.startswith("data/source_audio/"):
        return "sources/" + norm[len("data/source_audio/") :]
    return None


def resolve_user_path(raw: str) -> Path:
    """Resolve a user path as absolute-if-present, otherwise pack-relative."""
    text = (raw or "").strip()
    if not text:
        raise ValueError("Path is empty.")
    expanded = Path(text).expanduser()
    # Keep real absolute locations (including missing Windows drive paths).
    if expanded.is_absolute() and (expanded.exists() or bool(expanded.drive)):
        return expanded.resolve() if expanded.exists() else expanded
    # "/data/cards/…" and "data/cards/…" both live under the pack root.
    relative = text.lstrip("/\\")
    resolved = (PACK_ROOT / relative).resolve()
    if resolved.exists():
        return resolved
    legacy_rel = _legacy_pack_relative(relative)
    if legacy_rel:
        legacy = (PACK_ROOT / legacy_rel).resolve()
        if legacy.exists():
            return legacy
    return resolved


def get_style_lora_quick_filter_tags() -> list[str]:
    """Return tag ids for style LoRA picker quick-filter chips from config."""
    config = load_config()
    section = config.get("style_lora_picker")
    raw = section.get("quick_filter_tags") if isinstance(section, dict) else []
    if not isinstance(raw, list):
        return list(DEFAULT_CONFIG["style_lora_picker"]["quick_filter_tags"])
    seen: set[str] = set()
    tags: list[str] = []
    for item in raw:
        tag = str(item or "").strip().lower()
        if not tag or tag in seen:
            continue
        seen.add(tag)
        tags.append(tag)
    if tags:
        return tags
    return list(DEFAULT_CONFIG["style_lora_picker"]["quick_filter_tags"])


def get_character_card_quick_filter_tags() -> list[str]:
    """Return tag ids for Illustrious character card picker quick-filter chips from config."""
    config = load_config()
    section = config.get("character_card_picker")
    raw = section.get("quick_filter_tags") if isinstance(section, dict) else []
    if not isinstance(raw, list):
        return list(DEFAULT_CONFIG["character_card_picker"]["quick_filter_tags"])
    seen: set[str] = set()
    tags: list[str] = []
    for item in raw:
        tag = str(item or "").strip().lower()
        if not tag or tag in seen:
            continue
        seen.add(tag)
        tags.append(tag)
    if tags:
        return tags
    return list(DEFAULT_CONFIG["character_card_picker"]["quick_filter_tags"])


_PATH_KEY_LEGACY: dict[str, str] = {
    "minimax_h3_image_checkpoint_cards": "minimax_h3_checkpoint_cards",
    "minimax_h3_image_base_prompt_cards": "minimax_h3_base_prompt_cards",
    "minimax_h3_image_style_prompt_cards": "minimax_h3_style_prompt_cards",
    "minimax_h3_image_style_cards": "minimax_h3_style_cards",
    "minimax_h3_image_character_cards": "minimax_h3_character_cards",
}


def get_path_setting(key: str) -> str:
    """Return a configured path string for the given paths key."""
    config = load_config()
    paths = config.get("paths", {})
    default = DEFAULT_CONFIG["paths"].get(key, "")
    raw = paths.get(key)
    if raw is None:
        legacy = _PATH_KEY_LEGACY.get(key)
        if legacy:
            raw = paths.get(legacy)
    if raw is None:
        raw = default
    return str(raw)


def get_configured_dir(key: str, *, create: bool = True) -> Path:
    """Return a configured directory, creating it if needed."""
    directory = resolve_user_path(get_path_setting(key))
    if create:
        directory.mkdir(parents=True, exist_ok=True)
    return directory


def get_card_template_path(filename: str) -> Path:
    """Return the path to an Illustrious card YAML template."""
    return ILLUSTRIOUS_TEMPLATE_DIR / filename


def get_checkpoint_template_path(filename: str = "checkpoint_card.yaml") -> Path:
    """Return the path to a checkpoint card YAML template."""
    return CHECKPOINT_TEMPLATE_DIR / filename


def resolve_upscale_prompt_card_path(filename: str | Path) -> Path:
    """Resolve a YAML file under the configured upscale prompt card folder."""
    text = str(filename).replace("\\", "/").strip()
    if not text or "/" in text or ".." in text:
        raise ValueError("Upscale prompt card path must be a file name.")
    name = Path(text).name
    if not name:
        raise ValueError("Upscale prompt card path must be a file name.")
    card_path = get_configured_dir("upscale_prompt_cards", create=False) / name
    if not card_path.is_file():
        raise FileNotFoundError(f"Upscale prompt card not found: {name}")
    return card_path.resolve()


def get_character_cards_path_setting() -> str:
    """Return the configured character cards path string."""
    return get_path_setting("character_cards")


def get_character_cards_dir() -> Path:
    """Return the configured character card directory, creating it if needed."""
    return get_configured_dir("character_cards")


def get_archetype_cards_path_setting() -> str:
    """Return the configured archetype cards path string."""
    return get_path_setting("archetype_cards")


def get_archetype_cards_dir() -> Path:
    """Return the configured archetype card directory, creating it if needed."""
    return get_configured_dir("archetype_cards")


def get_openpose_dir() -> Path | None:
    """Return the configured OpenPose image directory, or None if unset."""
    raw = get_path_setting("openpose").strip()
    if not raw:
        return None
    directory = resolve_user_path(raw)
    return directory


def save_section_name(profile: str = SAVE_PROFILE_ILLUSTRIOUS) -> str:
    """Return the config.yaml section for a save profile."""
    text = normalize_save_profile(profile)
    if text == SAVE_PROFILE_ILLUSTRIOUS:
        return "save_illustrious"
    return f"save_{text}"


def get_save_config(profile: str = SAVE_PROFILE_ILLUSTRIOUS) -> dict[str, Any]:
    """Return merged save/gallery settings for one profile from config.yaml."""
    config = load_config()
    section = save_section_name(profile)
    save = config.get(section)
    if not isinstance(save, dict) and section == "save_minimax_h3_image":
        save = config.get("save_minimax_h3")
    if not isinstance(save, dict) and section == "save_illustrious":
        save = config.get("save")
    default = DEFAULT_CONFIG.get(section)
    if not isinstance(default, dict):
        default = DEFAULT_CONFIG["save_illustrious"]
    return save if isinstance(save, dict) else copy.deepcopy(default)


def save_mode_choices(profile: str = SAVE_PROFILE_ILLUSTRIOUS) -> list[str]:
    """Return configured save-mode names, keeping the default mode first when present."""
    save = get_save_config(profile)
    modes = save.get("modes", {})
    names = [str(name) for name in modes] if isinstance(modes, dict) else []
    if not names:
        section = save_section_name(profile)
        default_modes = DEFAULT_CONFIG.get(section, {}).get("modes", {})
        names = [str(name) for name in default_modes] if isinstance(default_modes, dict) else []
    default = str(save.get("default_mode") or (names[0] if names else "collection"))
    if default in names:
        names = [default] + [name for name in names if name != default]
    return names


def generic_save_profile_choices() -> list[str]:
    """Return generic save profiles that have a save_* config section."""
    config = load_config()
    names: list[str] = []
    for key in list(DEFAULT_CONFIG) + list(config):
        text = str(key)
        if not text.startswith("save_") or text == "save_illustrious":
            continue
        profile = normalize_save_profile(text[5:])
        if profile == SAVE_PROFILE_ILLUSTRIOUS:
            continue
        if profile and profile not in names:
            names.append(profile)
    legacy = config.get("save_minimax_h3")
    if isinstance(legacy, dict) and SAVE_PROFILE_MINIMAX_H3_IMAGE not in names:
        names.append(SAVE_PROFILE_MINIMAX_H3_IMAGE)
    if SAVE_PROFILE_KREA2 in names:
        names = [SAVE_PROFILE_KREA2] + [name for name in names if name != SAVE_PROFILE_KREA2]
    return names or [SAVE_PROFILE_KREA2]


def get_checkpoint_family_defaults(family: str = "") -> dict[str, Any]:
    """Return default loader, text encoder, and VAE paths for a checkpoint card family."""
    config = load_config()
    rows = config.get("checkpoint_defaults", {})
    if not isinstance(rows, dict):
        rows = DEFAULT_CONFIG.get("checkpoint_defaults", {})
    wanted = (family or "").strip()
    if wanted and wanted in rows and isinstance(rows[wanted], dict):
        return copy.deepcopy(rows[wanted])
    return {}


def get_gallery_root(override: str = "", profile: str = SAVE_PROFILE_ILLUSTRIOUS) -> Path:
    """Return the workflow gallery root, or the configured default for a profile."""
    save = get_save_config(profile)
    raw = (override or "").strip() or str(save.get("gallery_root") or "")
    if not raw:
        section = save_section_name(profile)
        default = DEFAULT_CONFIG.get(section) if isinstance(DEFAULT_CONFIG.get(section), dict) else {}
        raw = str((default or {}).get("gallery_root") or DEFAULT_CONFIG["save_illustrious"]["gallery_root"])
    return resolve_user_path(raw)


def get_source_root(*, create: bool = True) -> Path:
    """Return the configured production source folder (audio, video, references)."""
    return get_configured_dir("source_root", create=create)


def _sanitize_voice_name(value: str, fallback: str = "sample") -> str:
    import re

    unsafe = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')
    text = unsafe.sub("_", str(value or "").strip()).replace(" ", "_")
    text = re.sub(r"_+", "_", text).strip(" ._")
    return text or fallback


def resolve_voice_sample_path(sample_name: str, *, format: str = "flac") -> tuple[Path, Path]:
    """Resolve source_samples/<name> under paths.source_root."""
    name = _sanitize_voice_name(sample_name)
    fmt = (format or "flac").lower().lstrip(".")
    root = get_source_root(create=True)
    rel_dir = Path("source_samples") / name
    directory = (root / rel_dir).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    file_path = (directory / f"{name}.{fmt}").resolve()
    return directory, file_path
