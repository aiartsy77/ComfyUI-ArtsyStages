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
        "character_cards": "/cards/illustrious/characters",
        "archetype_cards": "/cards/illustrious/archetypes",
        "clothing_cards": "/cards/illustrious/clothing",
        "location_cards": "/cards/illustrious/locations",
        "perspective_cards": "/cards/illustrious/perspectives",
        "expression_cards": "/cards/illustrious/expressions",
        "pose_cards": "/cards/illustrious/poses",
        "generic_pose_cards": "/cards/generic/poses",
        "generic_perspective_cards": "/cards/generic/perspectives",
        "generic_expression_cards": "/cards/generic/expressions",
        "base_prompt_cards": "/cards/illustrious/base_prompts",
        "style_prompt_cards": "/cards/illustrious/style_prompts",
        "extra_cards": "/cards/illustrious/extras",
        "substrate_cards": "/cards/illustrious/substrates",
        "style_cards": "/cards/illustrious/styles",
        "upscale_prompt_cards": "/cards/upscale",
        "checkpoint_cards": "/cards/krea2/checkpoints",
        "krea2_base_prompt_cards": "/cards/krea2/base_prompts",
        "krea2_style_prompt_cards": "/cards/krea2/style_prompts",
        "krea2_style_cards": "/cards/krea2/styles",
        "openpose": "",
        "source_root": "/sources",
    },
    "checkpoint_defaults": {
        "krea_2": {
            "loader": "krea2",
            "text_encoder": "qwen3vl_4b_fp8_scaled.safetensors",
            "vae": "qwen_image_vae.safetensors",
        },
    },
    "save": {
        "gallery_root": "D:/ai_galleries3",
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
}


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


def resolve_user_path(raw: str) -> Path:
    """Resolve a user path as absolute-if-present, otherwise pack-relative."""
    text = (raw or "").strip()
    if not text:
        raise ValueError("Path is empty.")
    expanded = Path(text).expanduser()
    # Keep real absolute locations (including missing Windows drive paths).
    if expanded.is_absolute() and (expanded.exists() or bool(expanded.drive)):
        return expanded.resolve() if expanded.exists() else expanded
    # "/cards/characters" and "cards/characters" both live under the pack root.
    relative = text.lstrip("/\\")
    return (PACK_ROOT / relative).resolve()


def get_path_setting(key: str) -> str:
    """Return a configured path string for the given paths key."""
    config = load_config()
    paths = config.get("paths", {})
    default = DEFAULT_CONFIG["paths"].get(key, "")
    raw = paths.get(key, default)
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


def get_save_config() -> dict[str, Any]:
    """Return merged save/gallery settings from config.yaml."""
    config = load_config()
    save = config.get("save", {})
    return save if isinstance(save, dict) else copy.deepcopy(DEFAULT_CONFIG["save"])


def save_mode_choices() -> list[str]:
    """Return configured save-mode names, keeping collection first when present."""
    modes = get_save_config().get("modes", {})
    names = [str(name) for name in modes] if isinstance(modes, dict) else []
    if not names:
        names = list(DEFAULT_CONFIG["save"]["modes"])
    default = str(get_save_config().get("default_mode") or "collection")
    if default in names:
        names = [default] + [name for name in names if name != default]
    return names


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


def get_gallery_root(override: str = "") -> Path:
    """Return the workflow gallery root, or the configured default."""
    raw = (override or "").strip() or str(get_save_config().get("gallery_root") or "")
    if not raw:
        raw = str(DEFAULT_CONFIG["save"]["gallery_root"])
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
