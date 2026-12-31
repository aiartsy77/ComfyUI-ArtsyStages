"""Generic checkpoint card loading, overrides, and model loading."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import yaml

from ..shared.config import (
    PACK_ROOT,
    get_checkpoint_family_defaults,
    get_checkpoint_template_path,
    get_configured_dir,
    get_path_setting,
)
from ..shared.favorites import (
    KREA2_FAVORITES_STORE,
    card_favorites_json_path,
    path_is_favorite,
    resolve_favorites_json_path,
    update_favorite_paths,
)

CARD_EXTENSIONS = {".yaml", ".yml"}
CHECKPOINT_FAVORITES_FILE = "checkpoint_card_favorites.json"
_SAFE_SEGMENT = re.compile(r"[^A-Za-z0-9._ -]+")
_SAFE_ID = re.compile(r"[^A-Za-z0-9._-]+")
FALLBACK_SAMPLERS = (
    "euler",
    "euler_ancestral",
    "er_sde",
    "dpmpp_2m",
    "dpmpp_2m_sde",
    "res_multistep",
)
FALLBACK_SCHEDULERS = ("simple", "normal", "karras", "beta", "sgm_uniform", "exponential")
IMPACT_ADDITIONAL_SCHEDULERS = (
    "AYS SDXL",
    "AYS SD1",
    "AYS SVD",
    "GITS[coeff=1.2]",
    "LTXV[default]",
    "OSS FLUX",
    "OSS Wan",
    "OSS Chroma",
)
FALLBACK_DETAILER_SCHEDULERS: tuple[str, ...] = FALLBACK_SCHEDULERS + IMPACT_ADDITIONAL_SCHEDULERS

CHECKPOINT_CARD_TEMPLATE: dict[str, Any] = {
    "id": "",
    "name": "",
    "family": "",
    "loader": "checkpoint",
    "checkpoint": "",
    "text_encoder": "",
    "vae": "",
    "sampler": "euler",
    "scheduler": "simple",
    "cfg": 1.0,
    "steps": 8,
    "tags": [],
    "notes": "",
}


def _as_text(value: Any) -> str:
    """Coerce a YAML scalar to a stripped string."""
    if value is None:
        return ""
    return str(value).strip()


def _as_float(value: Any, default: float = 1.0) -> float:
    """Coerce a YAML scalar to float."""
    if isinstance(value, bool) or value is None or value == "":
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _as_int(value: Any, default: int = 8) -> int:
    """Coerce a YAML scalar to int."""
    if isinstance(value, bool) or value is None or value == "":
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _as_bool(value: Any, default: bool = False) -> bool:
    """Coerce a widget value to bool."""
    if isinstance(value, bool):
        return value
    if value in (None, ""):
        return default
    if isinstance(value, (int, float)):
        return bool(value)
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def _as_str_list(value: Any) -> list[str]:
    """Coerce a list or comma-separated string to unique non-empty strings."""
    items: list[str] = []
    if isinstance(value, str):
        raw_items = [part.strip() for part in value.split(",")]
    elif isinstance(value, list):
        raw_items = [_as_text(item) for item in value]
    else:
        raw_items = []
    seen: set[str] = set()
    for item in raw_items:
        if not item or item in seen:
            continue
        seen.add(item)
        items.append(item)
    return items


def _posix_relative(path: Path, root: Path) -> str:
    """Return a forward-slash path relative to the cards directory."""
    return path.resolve().relative_to(root.resolve()).as_posix()


def sampler_choices() -> tuple[str, ...]:
    """Return ComfyUI sampler names, with a small fallback list."""
    try:
        from comfy.samplers import KSAMPLER_NAMES

        names = tuple(str(name) for name in KSAMPLER_NAMES)
        if names:
            return names
    except ImportError:
        pass
    return FALLBACK_SAMPLERS


def scheduler_choices() -> tuple[str, ...]:
    """Return ComfyUI scheduler names, with a small fallback list."""
    try:
        from comfy.samplers import SCHEDULER_NAMES

        names = tuple(str(name) for name in SCHEDULER_NAMES)
        if names:
            return names
    except ImportError:
        pass
    return FALLBACK_SCHEDULERS


def detailer_scheduler_choices() -> tuple[str, ...]:
    """Return Impact FaceDetailer scheduler names (wider than KSampler COMBO typing)."""
    try:
        from modules.impact import core as impact_core

        names = tuple(str(name) for name in impact_core.get_schedulers())
        if names:
            return names
    except ImportError:
        pass
    try:
        from comfy.samplers import SCHEDULER_HANDLERS

        names = tuple(str(name) for name in SCHEDULER_HANDLERS) + IMPACT_ADDITIONAL_SCHEDULERS
        if names:
            return names
    except ImportError:
        pass
    return FALLBACK_DETAILER_SCHEDULERS


def detailer_scheduler_combo_for_validation() -> list[str]:
    """Scheduler COMBO list for FaceDetailer links (must match Impact at validation time)."""
    try:
        from modules.impact import core as impact_core

        return list(impact_core.get_schedulers())
    except ImportError:
        return list(detailer_scheduler_choices())


def _ksampler_combo_types() -> tuple[Any, Any]:
    """Return KSampler combo types so outputs plug into sampler_name / scheduler inputs."""
    try:
        import comfy.samplers

        return comfy.samplers.KSampler.SAMPLERS, comfy.samplers.KSampler.SCHEDULERS
    except ImportError:
        return sampler_choices(), scheduler_choices()


_KSAMPLER_COMBO, _KSCHEDULER_COMBO = _ksampler_combo_types()

try:
    from comfy_api.internal import classproperty
except ImportError:

    def classproperty(method):  # type: ignore[misc]
        return property(method)


def _pick_named_choice(value: str, choices: tuple[str, ...], *, fallback: str) -> str:
    """Match a bus string to a known ComfyUI sampler or scheduler name."""
    clean = _as_text(value)
    if not choices:
        return clean or fallback
    if clean in choices:
        return clean
    by_lower = {name.lower(): name for name in choices}
    return by_lower.get(clean.lower(), fallback if fallback in choices else choices[0])


CHECKPOINT_FAMILY_PATH_KEYS: dict[str, str] = {
    "krea_2": "checkpoint_cards",
    "minimax_h3_image": "minimax_h3_image_checkpoint_cards",
}
CHECKPOINT_PATH_KEYS = ("checkpoint_cards", "minimax_h3_image_checkpoint_cards")


def checkpoint_path_key(family: str = "") -> str:
    """Return the config path key for a checkpoint card family."""
    key = _as_text(family).lower().replace("-", "_")
    return CHECKPOINT_FAMILY_PATH_KEYS.get(key, "checkpoint_cards")


def get_checkpoint_cards_dir(family: str = "") -> Path:
    """Return the configured checkpoint cards directory for a family."""
    return get_configured_dir(checkpoint_path_key(family))


def get_checkpoint_cards_path_setting(family: str = "") -> str:
    """Return the configured checkpoint cards path string for a family."""
    return get_path_setting(checkpoint_path_key(family))


def _checkpoint_search_dirs(family: str = "") -> list[Path]:
    """Return checkpoint card directories to search for a family."""
    wanted = _as_text(family)
    if wanted:
        return [get_checkpoint_cards_dir(wanted)]
    dirs: list[Path] = []
    seen: set[Path] = set()
    for path_key in CHECKPOINT_PATH_KEYS:
        directory = get_configured_dir(path_key)
        resolved = directory.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        dirs.append(directory)
    return dirs


def empty_checkpoint_card() -> dict[str, Any]:
    """Return a blank checkpoint card."""
    return {
        "id": "",
        "name": "",
        "family": "",
        "loader": "checkpoint",
        "checkpoint": "",
        "text_encoder": "",
        "vae": "",
        "sampler": "euler",
        "scheduler": "simple",
        "cfg": 1.0,
        "steps": 8,
        "tags": [],
        "notes": "",
    }


def dump_checkpoint_card(card: dict[str, Any]) -> str:
    """Serialize a checkpoint card to YAML."""
    return yaml.safe_dump(normalize_checkpoint_card(card), sort_keys=False, allow_unicode=True)


def get_template_yaml() -> str:
    """Return the checkpoint card template YAML text."""
    template_path = get_checkpoint_template_path()
    if template_path.is_file():
        return template_path.read_text(encoding="utf-8")
    return dump_checkpoint_card(empty_checkpoint_card())


def list_checkpoint_card_files(family: str = "") -> list[str]:
    """Return YAML card paths from the configured directory, including subfolders."""
    directory = get_checkpoint_cards_dir(family).resolve()
    names = [
        _posix_relative(path, directory)
        for path in directory.rglob("*")
        if path.is_file() and path.suffix.lower() in CARD_EXTENSIONS
    ]
    names.sort(key=str.lower)
    return names


def list_checkpoint_card_folders(family: str = "") -> list[str]:
    """Return subfolder paths under the checkpoint cards directory."""
    directory = get_checkpoint_cards_dir(family).resolve()
    folders = [
        _posix_relative(path, directory)
        for path in directory.rglob("*")
        if path.is_dir()
    ]
    folders.sort(key=str.lower)
    return folders


def resolve_checkpoint_card_path(
    relative_path: str,
    *,
    must_exist: bool = True,
    family: str = "",
) -> Path:
    """Resolve a card path inside a checkpoint cards directory."""
    raw = (relative_path or "").strip().replace("\\", "/")
    if not raw:
        raise ValueError("Checkpoint card path is empty.")
    if Path(raw).suffix.lower() not in CARD_EXTENSIONS:
        raise ValueError("Checkpoint cards must use a .yaml or .yml extension.")
    dirs = _checkpoint_search_dirs(family)
    missing: Path | None = None
    for cards_dir in dirs:
        root = cards_dir.resolve()
        card_path = (root / raw).resolve()
        if not card_path.is_relative_to(root):
            raise ValueError(f"Checkpoint card path escapes the cards directory: {raw}")
        if card_path.is_file() or not must_exist:
            return card_path
        missing = card_path
    if must_exist:
        raise FileNotFoundError(f"Checkpoint card not found: {missing or raw}")
    return (dirs[0].resolve() / raw).resolve()


def sanitize_checkpoint_card_relative_path(folder: str, filename: str) -> str:
    """Build a safe relative card path from a folder and filename."""
    raw_name = Path((filename or "").strip()).name
    if not raw_name:
        raise ValueError("Checkpoint card filename is empty.")
    stem = Path(raw_name).stem.strip()
    suffix = Path(raw_name).suffix.lower() or ".yaml"
    if suffix not in CARD_EXTENSIONS:
        raise ValueError("Checkpoint cards must use a .yaml or .yml extension.")
    safe_stem = _SAFE_SEGMENT.sub("_", stem).strip(" ._")
    if not safe_stem:
        raise ValueError("Checkpoint card filename is invalid.")
    parts: list[str] = []
    for segment in (folder or "").replace("\\", "/").split("/"):
        cleaned = _SAFE_SEGMENT.sub("_", segment.strip()).strip(" ._")
        if cleaned in {"", ".", ".."}:
            continue
        parts.append(cleaned)
    parts.append(f"{safe_stem}{suffix}")
    return "/".join(parts)


def sanitize_card_id(value: str) -> str:
    """Normalize a card id."""
    cleaned = _SAFE_ID.sub("_", (value or "").strip()).strip(" ._")
    if not cleaned:
        raise ValueError("Card id is empty.")
    return cleaned


def _read_yaml_mapping(card_path: Path) -> dict[str, Any]:
    """Read a YAML mapping from disk, treating empty files as empty cards."""
    with card_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValueError(f"Checkpoint card must be a YAML mapping: {card_path}")
    return data


def parse_checkpoint_card_yaml(yaml_text: str) -> dict[str, Any]:
    """Parse YAML text and require a mapping."""
    try:
        data = yaml.safe_load(yaml_text) if (yaml_text or "").strip() else {}
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid YAML: {exc}") from exc
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise ValueError("Checkpoint card YAML must be a mapping.")
    return data


def normalize_checkpoint_card(card: dict[str, Any] | None, *, fallback_id: str = "") -> dict[str, Any]:
    """Fill missing checkpoint card keys and coerce types."""
    raw = card if isinstance(card, dict) else {}
    ident = _as_text(raw.get("id")) or fallback_id
    name = _as_text(raw.get("name")) or ident
    family = _as_text(raw.get("family"))
    loader = _as_text(raw.get("loader")).lower() or "checkpoint"
    sampler = _as_text(raw.get("sampler")) or "euler"
    scheduler = _as_text(raw.get("scheduler")) or "simple"
    family_defaults = get_checkpoint_family_defaults(family)
    default_loader = _as_text(family_defaults.get("loader")).lower()
    if loader == "checkpoint" and default_loader in {"krea2", "minimax_h3"}:
        loader = default_loader
    text_encoder = _as_text(raw.get("text_encoder")) or _as_text(family_defaults.get("text_encoder"))
    vae = _as_text(raw.get("vae")) or _as_text(family_defaults.get("vae"))
    return {
        "id": ident,
        "name": name,
        "family": family,
        "loader": loader,
        "checkpoint": _as_text(raw.get("checkpoint")).replace("\\", "/"),
        "text_encoder": text_encoder.replace("\\", "/"),
        "vae": vae.replace("\\", "/"),
        "sampler": sampler,
        "scheduler": scheduler,
        "cfg": _as_float(raw.get("cfg"), 1.0),
        "steps": max(1, _as_int(raw.get("steps"), 8)),
        "tags": _as_str_list(raw.get("tags")),
        "notes": _as_text(raw.get("notes")),
    }


def load_checkpoint_card(filename: str | Path, *, family: str = "") -> dict[str, Any]:
    """Load a checkpoint card YAML file and fill missing keys from the template."""
    card_path = resolve_checkpoint_card_path(str(filename), family=family)
    loaded = _read_yaml_mapping(card_path)
    return normalize_checkpoint_card(loaded, fallback_id=card_path.stem)


def read_checkpoint_card_text(relative_path: str, *, family: str = "") -> str:
    """Return the raw YAML text of a checkpoint card."""
    return resolve_checkpoint_card_path(relative_path, family=family).read_text(encoding="utf-8")


def validate_checkpoint_card(card: dict[str, Any], *, relative_path: str = "") -> dict[str, Any]:
    """Normalize a checkpoint card before saving."""
    normalized = normalize_checkpoint_card(card, fallback_id=Path(relative_path).stem)
    if not normalized["id"]:
        normalized["id"] = Path(relative_path).stem
    if normalized["id"]:
        normalized["id"] = sanitize_card_id(normalized["id"])
    if not normalized["name"]:
        normalized["name"] = normalized["id"]
    if not normalized["checkpoint"]:
        raise ValueError("Checkpoint card needs a checkpoint path.")
    return normalized


def save_checkpoint_card_yaml(
    relative_path: str,
    yaml_text: str,
    *,
    overwrite: bool = False,
    family: str = "",
) -> str:
    """Validate and write checkpoint card YAML, preserving the pasted text after validation."""
    parsed = parse_checkpoint_card_yaml(yaml_text)
    card_family = family or _as_text(parsed.get("family"))
    card_path = resolve_checkpoint_card_path(relative_path, must_exist=False, family=card_family)
    cards_dir = get_checkpoint_cards_dir(card_family)
    stored_path = (
        _posix_relative(card_path, cards_dir)
        if card_path.exists()
        else relative_path.replace("\\", "/")
    )
    validate_checkpoint_card(parsed, relative_path=stored_path)
    if card_path.exists() and not overwrite:
        raise FileExistsError(f"Checkpoint card already exists: {relative_path}")
    card_path.parent.mkdir(parents=True, exist_ok=True)
    text = yaml_text if yaml_text.endswith("\n") else f"{yaml_text}\n"
    card_path.write_text(text, encoding="utf-8")
    return _posix_relative(card_path, cards_dir)


def save_checkpoint_card(
    relative_path: str,
    card: dict[str, Any],
    *,
    overwrite: bool = False,
    family: str = "",
) -> str:
    """Write a normalized checkpoint card YAML file and return its relative path."""
    if not isinstance(card, dict):
        raise ValueError("Checkpoint card data must be a mapping.")
    stored_path = relative_path.replace("\\", "/")
    normalized = validate_checkpoint_card(card, relative_path=stored_path)
    card_family = family or _as_text(normalized.get("family"))
    card_path = resolve_checkpoint_card_path(relative_path, must_exist=False, family=card_family)
    if card_path.exists() and not overwrite:
        raise FileExistsError(f"Checkpoint card already exists: {relative_path}")
    card_path.parent.mkdir(parents=True, exist_ok=True)
    card_path.write_text(dump_checkpoint_card(normalized), encoding="utf-8")
    return _posix_relative(card_path, get_checkpoint_cards_dir(card_family))


def load_favorite_paths() -> set[str]:
    """Load favorite card paths from disk."""
    path = resolve_favorites_json_path(KREA2_FAVORITES_STORE, CHECKPOINT_FAVORITES_FILE)
    if not path.is_file():
        return set()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return set()
    if not isinstance(data, list):
        return set()
    return {str(item).replace("\\", "/") for item in data if str(item).strip()}


def save_favorite_paths(paths: set[str]) -> None:
    """Persist favorite card paths."""
    path = card_favorites_json_path(KREA2_FAVORITES_STORE, CHECKPOINT_FAVORITES_FILE)
    path.parent.mkdir(parents=True, exist_ok=True)
    ordered = sorted(paths, key=str.lower)
    path.write_text(json.dumps(ordered, indent=2) + "\n", encoding="utf-8")


def set_checkpoint_card_favorite(relative_path: str, favorite: bool, *, family: str = "") -> bool:
    """Mark or unmark a card as favorite. Returns the stored favorite state."""
    resolve_checkpoint_card_path(relative_path, family=family)
    stored = relative_path.replace("\\", "/")
    favorites = update_favorite_paths(
        load_favorite_paths(),
        stored=stored,
        relative_path=relative_path,
        favorite=favorite,
    )
    save_favorite_paths(favorites)
    return path_is_favorite(stored, favorites)


def delete_checkpoint_card(relative_path: str, *, family: str = "") -> str:
    """Delete a checkpoint card file and drop it from favorites."""
    card_path = resolve_checkpoint_card_path(relative_path, family=family)
    stored = relative_path.replace("\\", "/")
    card_path.unlink()
    favorites = update_favorite_paths(
        load_favorite_paths(),
        stored=stored,
        relative_path=relative_path,
        favorite=False,
    )
    save_favorite_paths(favorites)
    return stored


def summarize_checkpoint_card(relative_path: str, *, family: str = "") -> dict[str, Any]:
    """Return list metadata for one checkpoint card, including invalid files."""
    favorites = load_favorite_paths()
    folder = str(Path(relative_path).parent.as_posix())
    if folder == ".":
        folder = ""
    summary: dict[str, Any] = {
        "path": relative_path,
        "filename": Path(relative_path).name,
        "folder": folder,
        "id": Path(relative_path).stem,
        "name": Path(relative_path).stem,
        "family": "",
        "loader": "checkpoint",
        "checkpoint": "",
        "sampler": "",
        "scheduler": "",
        "cfg": 1.0,
        "steps": 8,
        "tags": [],
        "favorite": path_is_favorite(relative_path, favorites),
        "error": "",
        "notes": "",
    }
    try:
        card = load_checkpoint_card(relative_path, family=family)
    except (OSError, ValueError, yaml.YAMLError) as exc:
        summary["error"] = str(exc)
        return summary
    summary.update(
        {
            "id": card["id"],
            "name": card["name"],
            "family": card["family"],
            "loader": card["loader"],
            "checkpoint": card["checkpoint"],
            "sampler": card["sampler"],
            "scheduler": card["scheduler"],
            "cfg": card["cfg"],
            "steps": card["steps"],
            "tags": card["tags"],
            "notes": card["notes"],
        }
    )
    return summary


def _build_checkpoint_catalog(*, include_template: bool = True, family: str = "") -> dict[str, Any]:
    """Build the uncached checkpoint card catalog payload."""
    wanted = _as_text(family)
    cards = []
    for path in list_checkpoint_card_files(wanted):
        summary = summarize_checkpoint_card(path, family=wanted)
        if wanted and _as_text(summary.get("family")) != wanted:
            continue
        cards.append(summary)
    return {
        "directory": str(get_checkpoint_cards_dir(wanted)),
        "configured_path": get_checkpoint_cards_path_setting(wanted),
        "config_file": str(PACK_ROOT / "config.yaml"),
        "template_file": str(get_checkpoint_template_path()),
        "cards": cards,
        "folders": list_checkpoint_card_folders(),
        "template": empty_checkpoint_card() if include_template else {},
        "template_yaml": get_template_yaml() if include_template else "",
        "family": wanted,
    }


def list_checkpoint_cards(
    *,
    refresh: bool = False,
    include_template: bool = True,
    family: str = "",
) -> dict[str, Any]:
    """Return picker payload: cards, folders, and path configuration."""
    from ..shared.card_catalog_cache import cached_catalog_list

    wanted = _as_text(family)
    return cached_catalog_list(
        "checkpoint_cards",
        refresh=refresh,
        build=lambda: _build_checkpoint_catalog(include_template=include_template, family=wanted),
        load_favorites=load_favorite_paths,
        variant=f"tpl={int(include_template)}|family={wanted}",
    )


def apply_checkpoint_overrides(
    card: dict[str, Any] | None,
    *,
    override_sampler: bool = False,
    sampler: str = "",
    override_scheduler: bool = False,
    scheduler: str = "",
    override_cfg: bool = False,
    cfg: float = 1.0,
    override_steps: bool = False,
    steps: int = 8,
) -> dict[str, Any]:
    """Return a checkpoint card with optional sampler setting overrides applied."""
    resolved = normalize_checkpoint_card(card)
    if _as_bool(override_sampler) and _as_text(sampler):
        resolved["sampler"] = _as_text(sampler)
    if _as_bool(override_scheduler) and _as_text(scheduler):
        resolved["scheduler"] = _as_text(scheduler)
    if _as_bool(override_cfg):
        resolved["cfg"] = float(cfg)
    if _as_bool(override_steps):
        resolved["steps"] = max(1, int(steps))
    return resolved


def resolve_comfy_model_name(folder_key: str, relative_path: str, *, label: str) -> str:
    """Match a card path to a ComfyUI models filename."""
    wanted = _as_text(relative_path).replace("\\", "/")
    if not wanted:
        raise ValueError(f"Checkpoint card has an empty {label} path.")
    try:
        import folder_paths
    except ImportError as exc:
        raise RuntimeError("ComfyUI folder_paths is not available.") from exc
    names = folder_paths.get_filename_list(folder_key)
    for name in names:
        if str(name).replace("\\", "/") == wanted:
            return str(name)
    lowered = wanted.casefold()
    for name in names:
        if str(name).replace("\\", "/").casefold() == lowered:
            return str(name)
    bare = Path(wanted).name
    for name in names:
        if Path(str(name)).name.casefold() == bare.casefold():
            return str(name)
    raise FileNotFoundError(f"{label} not found in ComfyUI models/{folder_key}: {wanted}")


def resolve_comfy_checkpoint_name(checkpoint: str) -> str:
    """Match a card checkpoint path to a ComfyUI checkpoints filename."""
    return resolve_comfy_model_name("checkpoints", checkpoint, label="Checkpoint")


def _load_krea2_card_models(resolved: dict[str, Any]) -> tuple[Any, Any, Any, str]:
    """Load Krea 2 DiT from checkpoints plus shared text encoder and VAE."""
    import comfy.sd
    import folder_paths
    from nodes import CLIPLoader, VAELoader

    ckpt_name = resolve_comfy_checkpoint_name(resolved["checkpoint"])
    ckpt_path = folder_paths.get_full_path_or_raise("checkpoints", ckpt_name)
    model = comfy.sd.load_checkpoint_guess_config_model_only(
        ckpt_path,
        embedding_directory=folder_paths.get_folder_paths("embeddings"),
    )
    te_name = resolve_comfy_model_name("text_encoders", resolved["text_encoder"], label="Text encoder")
    vae_name = resolve_comfy_model_name("vae", resolved["vae"], label="VAE")
    clip = CLIPLoader().load_clip(te_name, type="krea2")[0]
    vae = VAELoader().load_vae(vae_name)[0]
    if clip is None:
        raise RuntimeError(
            f"Failed to load Krea 2 text encoder '{te_name}'. "
            "Use CLIPLoader type krea2 with qwen3vl_4b in models/text_encoders."
        )
    if vae is None:
        raise RuntimeError(f"Failed to load Krea 2 VAE '{vae_name}'.")
    return (model, clip, vae, ckpt_name.replace("\\", "/"))


def _load_minimax_h3_card_models(resolved: dict[str, Any]) -> tuple[Any, Any, Any, str]:
    """Load MiniMax H3 Image DiT, CLIP, and VAE from a checkpoint card."""
    from nodes import CLIPLoader, UNETLoader, VAELoader

    unet_name = resolve_comfy_model_name(
        "diffusion_models",
        resolved["checkpoint"],
        label="Diffusion model",
    )
    te_name = resolve_comfy_model_name("text_encoders", resolved["text_encoder"], label="Text encoder")
    vae_name = resolve_comfy_model_name("vae", resolved["vae"], label="VAE")
    model = UNETLoader().load_unet(unet_name, "default")[0]
    clip = CLIPLoader().load_clip(te_name, type="minimax")[0]
    vae = VAELoader().load_vae(vae_name)[0]
    if model is None:
        raise RuntimeError(f"Failed to load MiniMax H3 Image DiT '{unet_name}'.")
    if clip is None:
        raise RuntimeError(
            f"Failed to load MiniMax H3 text encoder '{te_name}'. "
            "Use CLIPLoader type minimax with a Qwen3-VL H3 encoder in models/text_encoders."
        )
    if vae is None:
        raise RuntimeError(f"Failed to load MiniMax H3 Image VAE '{vae_name}'.")
    return (model, clip, vae, unet_name.replace("\\", "/"))


def load_checkpoint_card_models(card: dict[str, Any] | None) -> tuple[Any, Any, Any, str]:
    """Load MODEL, CLIP, and VAE from a checkpoint card."""
    resolved = normalize_checkpoint_card(card)
    loader = resolved.get("loader") or "checkpoint"
    if loader == "krea2":
        return _load_krea2_card_models(resolved)
    if loader == "minimax_h3":
        return _load_minimax_h3_card_models(resolved)
    if loader != "checkpoint":
        raise ValueError(f"Unsupported checkpoint card loader: {loader}")
    ckpt_name = resolve_comfy_checkpoint_name(resolved["checkpoint"])
    from nodes import CheckpointLoaderSimple

    model, clip, vae = CheckpointLoaderSimple().load_checkpoint(ckpt_name)
    if clip is None:
        raise RuntimeError(
            f"Checkpoint '{ckpt_name}' did not provide a text encoder. "
            "Krea 2 DiT files need loader: krea2; MiniMax H3 Image files need loader: minimax_h3 "
            "with text_encoder and vae on the card (see config.yaml checkpoint_defaults)."
        )
    if vae is None:
        raise RuntimeError(f"Checkpoint '{ckpt_name}' did not provide a VAE.")
    return (model, clip, vae, ckpt_name.replace("\\", "/"))


class SelectCheckpointCard:
    """Pick a checkpoint card and load its YAML payload."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "family": ("STRING", {"default": "", "multiline": False}),
                "card": ("STRING", {"default": "", "multiline": False}),
            },
        }

    RETURN_TYPES = ("CHECKPOINT_CARD", "STRING")
    RETURN_NAMES = ("card", "summary")
    FUNCTION = "select"
    CATEGORY = "ArtsyStages/Cards"

    def select(self, family: str = "", card: str = "") -> tuple[dict[str, Any], str]:
        loaded = load_checkpoint_card(card, family=family)
        wanted = _as_text(family)
        if wanted and loaded.get("family") and loaded["family"] != wanted:
            raise ValueError(f"Checkpoint card family is {loaded['family']}, expected {wanted}.")
        summary = (
            f"{loaded['name']} | {loaded['checkpoint']} | "
            f"{loaded['sampler']}/{loaded['scheduler']} | "
            f"{loaded['steps']} steps | CFG {loaded['cfg']}"
        )
        return (loaded, summary)

    @classmethod
    def IS_CHANGED(cls, family: str = "", card: str = "") -> float:
        try:
            return resolve_checkpoint_card_path(card, family=family).stat().st_mtime
        except (OSError, ValueError):
            return 0.0

    @classmethod
    def VALIDATE_INPUTS(cls, family: str = "", card: str = "") -> bool | str:
        try:
            resolve_checkpoint_card_path(card, family=family)
        except (OSError, ValueError) as exc:
            return str(exc)
        return True


class OverrideCheckpointSettings:
    """Override sampler, scheduler, CFG, and steps on a checkpoint card."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        samplers = sampler_choices()
        schedulers = scheduler_choices()
        return {
            "required": {
                "card": ("CHECKPOINT_CARD",),
                "override_sampler": ("BOOLEAN", {"default": False}),
                "sampler": (samplers, {"default": samplers[0]}),
                "override_scheduler": ("BOOLEAN", {"default": False}),
                "scheduler": (schedulers, {"default": schedulers[0]}),
                "override_cfg": ("BOOLEAN", {"default": False}),
                "cfg": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 100.0, "step": 0.1}),
                "override_steps": ("BOOLEAN", {"default": False}),
                "steps": ("INT", {"default": 8, "min": 1, "max": 10000}),
            },
        }

    RETURN_TYPES = ("CHECKPOINT_CARD", "INT", "FLOAT", "STRING", "STRING", "STRING")
    RETURN_NAMES = ("card", "steps", "cfg", "sampler_name", "scheduler", "checkpoint")
    FUNCTION = "override"
    CATEGORY = "ArtsyStages/Cards"

    def override(
        self,
        card: dict[str, Any],
        override_sampler: bool = False,
        sampler: str = "euler",
        override_scheduler: bool = False,
        scheduler: str = "simple",
        override_cfg: bool = False,
        cfg: float = 1.0,
        override_steps: bool = False,
        steps: int = 8,
    ) -> tuple[dict[str, Any], int, float, str, str, str]:
        resolved = apply_checkpoint_overrides(
            card,
            override_sampler=override_sampler,
            sampler=sampler,
            override_scheduler=override_scheduler,
            scheduler=scheduler,
            override_cfg=override_cfg,
            cfg=cfg,
            override_steps=override_steps,
            steps=steps,
        )
        return (
            resolved,
            int(resolved["steps"]),
            float(resolved["cfg"]),
            str(resolved["sampler"]),
            str(resolved["scheduler"]),
            str(resolved["checkpoint"]),
        )


class StringToSamplerName:
    """Convert a STRING bus value to a KSampler sampler_name combo input."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "sampler_name": ("STRING", {"forceInput": True, "default": "euler"}),
            },
        }

    RETURN_TYPES = (_KSAMPLER_COMBO,)
    RETURN_NAMES = ("sampler_name",)
    FUNCTION = "convert"
    CATEGORY = "ArtsyStages/Cards"

    def convert(self, sampler_name: str = "euler") -> tuple[str]:
        choices = sampler_choices()
        return (_pick_named_choice(sampler_name, choices, fallback="euler"),)


class StringToScheduler:
    """Convert a STRING bus value to a KSampler scheduler combo input."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "scheduler": ("STRING", {"forceInput": True, "default": "simple"}),
            },
        }

    RETURN_TYPES = (_KSCHEDULER_COMBO,)
    RETURN_NAMES = ("scheduler",)
    FUNCTION = "convert"
    CATEGORY = "ArtsyStages/Cards"

    def convert(self, scheduler: str = "simple") -> tuple[str]:
        choices = scheduler_choices()
        return (_pick_named_choice(scheduler, choices, fallback="simple"),)


class StringToFaceDetailerScheduler:
    """Convert a STRING bus value to a FaceDetailer scheduler combo input."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "scheduler": ("STRING", {"forceInput": True, "default": "normal"}),
            },
        }

    # Resolved at prompt validation (same pattern as ImpactSchedulerAdapter).
    @classproperty
    def RETURN_TYPES(cls) -> tuple[list[str]]:
        return (detailer_scheduler_combo_for_validation(),)

    RETURN_NAMES = ("scheduler",)
    FUNCTION = "convert"
    CATEGORY = "ArtsyStages/Cards"

    def convert(self, scheduler: str = "normal") -> tuple[str]:
        choices = detailer_scheduler_choices()
        return (_pick_named_choice(scheduler, choices, fallback="normal"),)


class LoadCheckpointCard:
    """Load MODEL, CLIP, and VAE from a checkpoint card."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "card": ("CHECKPOINT_CARD",),
            },
        }

    RETURN_TYPES = ("MODEL", "CLIP", "VAE", "STRING")
    RETURN_NAMES = ("model", "clip", "vae", "checkpoint")
    FUNCTION = "load"
    CATEGORY = "ArtsyStages/Cards"

    def load(self, card: dict[str, Any]) -> tuple[Any, Any, Any, str]:
        return load_checkpoint_card_models(card)


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_SelectCheckpointCard": SelectCheckpointCard,
    "ArtsyStages_OverrideCheckpointSettings": OverrideCheckpointSettings,
    "ArtsyStages_StringToSamplerName": StringToSamplerName,
    "ArtsyStages_StringToScheduler": StringToScheduler,
    "ArtsyStages_StringToFaceDetailerScheduler": StringToFaceDetailerScheduler,
    "ArtsyStages_LoadCheckpointCard": LoadCheckpointCard,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_SelectCheckpointCard": "Select Checkpoint Card",
    "ArtsyStages_OverrideCheckpointSettings": "Override Checkpoint Settings",
    "ArtsyStages_StringToSamplerName": "String to Sampler Name",
    "ArtsyStages_StringToScheduler": "String to Scheduler",
    "ArtsyStages_StringToFaceDetailerScheduler": "String to FaceDetailer Scheduler",
    "ArtsyStages_LoadCheckpointCard": "Load Checkpoint Card",
}
