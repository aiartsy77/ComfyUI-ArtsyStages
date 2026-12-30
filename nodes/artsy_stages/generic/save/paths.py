"""Gallery path and filename resolution."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from ...shared.config import SAVE_PROFILE_KREA2, get_gallery_root, get_save_config, normalize_save_profile
from .constants import MANUAL_IMAGE_SAVE_PROFILES
from .modes import coerce_generic_save_mode
from .properties import labels_properties, render_generic_template
from .templates import derive_generic_save_tokens, render_path_segments, render_template
from .util import as_text, sanitize_segment


def shorten_for_max_path(directory: Path, filename: str, max_path: int) -> tuple[Path, str]:
    """Shorten the filename when the full path would exceed max_path."""
    full = directory / filename
    if max_path <= 0 or len(str(full)) <= max_path:
        return directory, filename
    stem = Path(filename).stem
    suffix = Path(filename).suffix or ".png"
    budget = max(16, max_path - len(str(directory)) - len(suffix) - 1)
    shortened = sanitize_segment(stem[:budget], "image")
    return directory, f"{shortened}{suffix}"


def unique_path(path: Path, on_conflict: str) -> Path:
    """Return a write path, incrementing the stem when keeping both files."""
    if on_conflict != "increment" or not path.exists():
        return path
    stem = path.stem
    suffix = path.suffix
    index = 2
    while True:
        candidate = path.with_name(f"{stem}_{index}{suffix}")
        if not candidate.exists():
            return candidate
        index += 1


def build_manual_image_filename(
    *,
    include_datetime: bool,
    include_seed: bool,
    custom_name: str,
    seed: int,
    separator: str,
) -> str:
    """Build a filename stem from enabled parts."""
    parts: list[str] = []
    if include_datetime:
        parts.append(datetime.now().strftime("%Y%m%d_%H%M%S"))
    if include_seed:
        parts.append(str(int(seed)))
    custom = sanitize_segment(custom_name, "")
    if custom:
        parts.append(custom)
    sep = as_text(separator) or "_"
    return sep.join(parts) if parts else "image"


def resolve_manual_image_save_path(
    *,
    profile: str,
    root_override: str = "",
    extra_subfolder: str = "none",
    custom_subfolder: str = "",
    include_datetime: bool = False,
    include_seed: bool = True,
    custom_name: str = "",
    seed: int = 0,
    separator: str = "_",
) -> tuple[str, str, str]:
    """Resolve a manual save path: gallery root (per profile config) / optional extra / filename."""
    chosen_profile = normalize_save_profile(profile) or MANUAL_IMAGE_SAVE_PROFILES[0]
    directory = get_gallery_root(root_override, profile=chosen_profile)
    extra = as_text(extra_subfolder) or "none"
    if extra == "date":
        directory = directory / datetime.now().strftime("%Y-%m-%d")
    elif extra == "custom":
        segment = sanitize_segment(custom_subfolder, "")
        if segment:
            directory = directory / segment
    stem = build_manual_image_filename(
        include_datetime=include_datetime,
        include_seed=include_seed,
        custom_name=custom_name,
        seed=seed,
        separator=separator,
    )
    file_name = f"{sanitize_segment(stem, 'image')}.png"
    max_path = int(get_save_config(chosen_profile).get("max_path") or 0)
    directory, file_name = shorten_for_max_path(directory, file_name, max_path)
    full_path = directory / file_name
    return (
        str(full_path).replace("\\", "/"),
        str(directory).replace("\\", "/"),
        file_name,
    )


def resolve_generic_save_path(
    labels: dict[str, Any] | None,
    *,
    profile: str = SAVE_PROFILE_KREA2,
    mode: str = "",
    path: str = "{character}",
    filename: str = "{tag}_{seed}",
    root: str = "",
) -> tuple[str, str, str]:
    """Resolve a gallery path from generic save properties, config modes, or custom templates."""
    chosen_profile = normalize_save_profile(profile) or SAVE_PROFILE_KREA2
    save = get_save_config(chosen_profile)
    tokens = derive_generic_save_tokens(labels_properties(labels))
    gallery_root = get_gallery_root(root, profile=chosen_profile)
    chosen_mode = coerce_generic_save_mode(chosen_profile, as_text(mode))
    directory = gallery_root
    if chosen_mode != "custom":
        modes = save.get("modes") if isinstance(save.get("modes"), dict) else {}
        if chosen_mode not in modes:
            raise ValueError(f"Unknown save mode: {chosen_mode}")
        spec = modes[chosen_mode] if isinstance(modes[chosen_mode], dict) else {}
        path = as_text(spec.get("path"))
        filename = as_text(spec.get("filename"))
        directory = directory / sanitize_segment(chosen_mode, "character")
    rendered_path = render_generic_template(path, tokens)
    for raw in rendered_path.replace("\\", "/").split("/"):
        cleaned = sanitize_segment(raw, "")
        if cleaned:
            directory = directory / cleaned
    stem = sanitize_segment(render_generic_template(filename, tokens), tokens.get("seed") or "image")
    file_name = stem if stem.lower().endswith(".png") else f"{stem}.png"
    max_path = int(save.get("max_path") or 0)
    directory, file_name = shorten_for_max_path(directory, file_name, max_path)
    full_path = directory / file_name
    return (
        str(full_path).replace("\\", "/"),
        str(directory).replace("\\", "/"),
        file_name,
    )


def resolve_save_path(
    labels: dict[str, Any],
    *,
    mode: str = "",
    root: str = "",
    project: str = "",
    group: str = "",
) -> tuple[str, str, str]:
    """Resolve full path, directory, and filename from labels and config templates."""
    save = get_save_config()
    modes = save.get("modes") if isinstance(save.get("modes"), dict) else {}
    chosen = as_text(mode) or as_text(save.get("default_mode")) or "collection"
    if chosen not in modes:
        raise ValueError(f"Unknown save mode: {chosen}")
    spec = modes[chosen] if isinstance(modes[chosen], dict) else {}
    tokens = dict(labels.get("tokens") or {})
    if as_text(project):
        tokens["project"] = sanitize_segment(project, "")
    if as_text(group):
        tokens["group"] = sanitize_segment(group, "")
    tokens["mode"] = sanitize_segment(chosen, "collection")
    if chosen == "project" and not tokens.get("project"):
        raise ValueError("Project mode needs a project name.")
    gallery_root = get_gallery_root(root)
    directory = gallery_root / tokens["mode"]
    for segment in render_path_segments(as_text(spec.get("path")), tokens):
        directory = directory / segment
    filename = sanitize_segment(render_template(as_text(spec.get("filename")), tokens), tokens.get("seed") or "image")
    if not filename.lower().endswith(".png"):
        filename = f"{filename}.png"
    max_path = int(save.get("max_path") or 0)
    directory, filename = shorten_for_max_path(directory, filename, max_path)
    full_path = directory / filename
    return (
        str(full_path).replace("\\", "/"),
        str(directory).replace("\\", "/"),
        filename,
    )