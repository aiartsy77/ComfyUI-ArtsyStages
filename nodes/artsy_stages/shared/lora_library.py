"""Discover ComfyUI LoRAs and resolve sidecar metadata for style cards."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

PREVIEW_EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp")
SIDECAR_SUFFIXES = (
    ".metadata.json",
    ".json",
    ".civitai.info",
    ".info",
)


def _as_text(value: Any) -> str:
    """Coerce a value to a stripped string."""
    if value is None:
        return ""
    return str(value).strip()


def _posix(path: str | Path) -> str:
    """Return a forward-slash path string."""
    return str(path).replace("\\", "/")


def _lora_roots() -> list[Path]:
    """Return ComfyUI's configured LoRA directories."""
    import folder_paths

    roots: list[Path] = []
    for raw in folder_paths.get_folder_paths("loras"):
        path = Path(raw)
        if path.is_dir():
            roots.append(path.resolve())
    return roots


def list_lora_files() -> list[str]:
    """Return ComfyUI-relative LoRA paths from every configured LoRA folder."""
    import folder_paths

    names = [_posix(name) for name in folder_paths.get_filename_list("loras")]
    names.sort(key=str.lower)
    return names


def resolve_lora_path(relative_path: str) -> Path:
    """Resolve a ComfyUI-relative LoRA path inside a configured LoRA folder."""
    import folder_paths

    raw = _posix(relative_path).lstrip("/")
    if not raw:
        raise ValueError("LoRA path is empty.")
    full = folder_paths.get_full_path("loras", raw)
    if not full:
        # folder_paths may keep Windows separators in its filename list.
        full = folder_paths.get_full_path("loras", raw.replace("/", "\\"))
    if not full:
        raise FileNotFoundError(f"LoRA not found: {relative_path}")
    path = Path(full).resolve()
    roots = _lora_roots()
    if roots and not any(path.is_relative_to(root) for root in roots):
        raise ValueError(f"LoRA path escapes configured folders: {relative_path}")
    return path


def _read_json(path: Path) -> dict[str, Any]:
    """Read a JSON object from disk, ignoring invalid files."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _sidecar_paths(lora_path: Path) -> list[Path]:
    """Return likely metadata sidecar paths for a LoRA file."""
    stem_path = lora_path.with_suffix("")
    candidates = [
        Path(str(stem_path) + suffix) for suffix in SIDECAR_SUFFIXES
    ]
    candidates.append(Path(str(lora_path) + ".json"))
    seen: set[Path] = set()
    found: list[Path] = []
    for candidate in candidates:
        resolved = candidate if candidate.is_file() else None
        if resolved is None or resolved in seen:
            continue
        seen.add(resolved)
        found.append(resolved)
    return found


def _trained_words(data: dict[str, Any]) -> list[str]:
    """Collect trigger words from common Civitai / LoRA-manager JSON shapes."""
    words: list[str] = []
    sources: list[Any] = [
        data.get("trainedWords"),
        data.get("trigger"),
        data.get("triggers"),
        data.get("activation text"),
        data.get("activation_text"),
    ]
    civitai = data.get("civitai")
    if isinstance(civitai, dict):
        sources.append(civitai.get("trainedWords"))
        sources.append(civitai.get("trained_words"))
    for source in sources:
        if isinstance(source, str):
            parts = [part.strip() for part in source.replace("\n", ",").split(",")]
            words.extend(part for part in parts if part)
        elif isinstance(source, list):
            for item in source:
                text = _as_text(item)
                if not text:
                    continue
                parts = [part.strip() for part in text.split(",")]
                words.extend(part for part in parts if part)
    unique: list[str] = []
    seen: set[str] = set()
    for word in words:
        key = word.lower()
        if key in seen:
            continue
        seen.add(key)
        unique.append(word)
    return unique


def _creator_from_json(data: dict[str, Any]) -> str:
    """Read a creator username from LoRA metadata JSON."""
    civitai = data.get("civitai")
    if isinstance(civitai, dict):
        creator = civitai.get("creator")
        if isinstance(creator, dict):
            username = _as_text(creator.get("username") or creator.get("name"))
            if username:
                return username
        username = _as_text(civitai.get("creator") if not isinstance(civitai.get("creator"), dict) else "")
        if username:
            return username
    creator = data.get("creator")
    if isinstance(creator, dict):
        return _as_text(creator.get("username") or creator.get("name"))
    return _as_text(creator)


def _model_name_from_json(data: dict[str, Any]) -> str:
    """Read a display name from LoRA metadata JSON."""
    for key in ("model_name", "modelName", "name"):
        value = _as_text(data.get(key))
        if value:
            return value
    civitai = data.get("civitai")
    if isinstance(civitai, dict):
        model = civitai.get("model")
        if isinstance(model, dict):
            value = _as_text(model.get("name"))
            if value:
                return value
        value = _as_text(civitai.get("name"))
        if value:
            return value
    return ""


def _preview_from_json(data: dict[str, Any], lora_path: Path) -> Path | None:
    """Resolve a local preview path stored in metadata JSON."""
    raw = _as_text(data.get("preview_url") or data.get("preview") or data.get("image"))
    if not raw or raw.startswith(("http://", "https://")):
        return None
    candidate = Path(raw)
    if not candidate.is_absolute():
        candidate = (lora_path.parent / candidate).resolve()
    else:
        candidate = candidate.resolve()
    if candidate.is_file() and candidate.suffix.lower() in PREVIEW_EXTENSIONS:
        return candidate
    return None


def _sibling_preview(lora_path: Path) -> Path | None:
    """Find a preview image that shares the LoRA filename stem."""
    stem = lora_path.with_suffix("")
    extras = [
        lora_path.parent / f"{lora_path.stem}.preview",
        lora_path.parent / f"{lora_path.name}.preview",
    ]
    for base in (stem, *extras):
        for extension in PREVIEW_EXTENSIONS:
            candidate = Path(str(base) + extension)
            if candidate.is_file():
                return candidate.resolve()
    return None


def _read_safetensors_metadata(lora_path: Path) -> dict[str, Any]:
    """Read the JSON header metadata from a .safetensors file."""
    if lora_path.suffix.lower() != ".safetensors":
        return {}
    try:
        with lora_path.open("rb") as handle:
            header_size = int.from_bytes(handle.read(8), "little")
            if header_size <= 0 or header_size > 100_000_000:
                return {}
            header = json.loads(handle.read(header_size))
    except (OSError, json.JSONDecodeError, ValueError):
        return {}
    if not isinstance(header, dict):
        return {}
    metadata = header.get("__metadata__")
    if isinstance(metadata, str):
        try:
            metadata = json.loads(metadata)
        except json.JSONDecodeError:
            return {}
    return metadata if isinstance(metadata, dict) else {}


def _safetensors_triggers(metadata: dict[str, Any]) -> list[str]:
    """Collect trigger phrases stored in safetensors metadata."""
    words: list[str] = []
    for key in (
        "modelspec.trigger_phrase",
        "ss_trigger_words",
        "trigger_phrase",
        "trigger",
        "trainedWords",
    ):
        words.extend(_trained_words({key if key == "trainedWords" else "trigger": metadata.get(key)}))
        raw = metadata.get(key)
        if isinstance(raw, str) and raw.strip():
            words.extend(_trained_words({"trigger": raw}))
    return _trained_words({"trainedWords": words})


def folder_creator(relative_path: str) -> str:
    """Guess the creator from the parent folder used to organize LoRAs."""
    parts = [part for part in _posix(relative_path).split("/") if part]
    if len(parts) < 2:
        return ""
    parent = parts[-2]
    generic = {
        "loras",
        "lora",
        "style",
        "styles",
        "character",
        "characters",
        "illustrious",
        "sdxl",
        "flux",
        "pony",
    }
    if parent.lower() in generic:
        return ""
    return parent


def resolve_lora_info(relative_path: str) -> dict[str, Any]:
    """Resolve display name, creator, trigger, file path, and preview for one LoRA."""
    relative = _posix(relative_path)
    lora_path = resolve_lora_path(relative)
    relative = _posix(relative)
    metadata: dict[str, Any] = {}
    for sidecar in _sidecar_paths(lora_path):
        loaded = _read_json(sidecar)
        if loaded:
            metadata = loaded
            break

    trigger_words = _trained_words(metadata)
    creator = _creator_from_json(metadata) or folder_creator(relative)
    name = _model_name_from_json(metadata) or lora_path.stem
    preview_path = _preview_from_json(metadata, lora_path) or _sibling_preview(lora_path)

    if not trigger_words:
        trigger_words = _safetensors_triggers(_read_safetensors_metadata(lora_path))

    preview_value = _posix(preview_path) if preview_path else ""
    return {
        "path": relative,
        "filename": lora_path.name,
        "folder": _posix(Path(relative).parent) if Path(relative).parent.as_posix() != "." else "",
        "stem": lora_path.stem,
        "name": name,
        "lora": lora_path.stem,
        "creator": creator,
        "trigger": ", ".join(trigger_words),
        "preview": preview_value,
        "has_preview": bool(preview_path),
        "file_path": _posix(lora_path),
        "weight": 1.0,
    }


def summarize_lora(relative_path: str) -> dict[str, Any]:
    """Return a compact browse row without parsing every sidecar."""
    relative = _posix(relative_path)
    folder = _posix(Path(relative).parent)
    if folder == ".":
        folder = ""
    stem = Path(relative).stem
    has_preview = False
    try:
        has_preview = _sibling_preview(resolve_lora_path(relative)) is not None
    except (OSError, ValueError, FileNotFoundError):
        has_preview = False
    return {
        "path": relative,
        "filename": Path(relative).name,
        "folder": folder,
        "stem": stem,
        "name": stem,
        "creator": folder_creator(relative),
        "has_preview": has_preview,
    }


def list_loras() -> dict[str, Any]:
    """Return the LoRA browser payload from ComfyUI's configured folders."""
    files = list_lora_files()
    loras = [summarize_lora(path) for path in files]
    folders = sorted({item["folder"] for item in loras if item["folder"]}, key=str.lower)
    return {
        "roots": [_posix(path) for path in _lora_roots()],
        "folders": folders,
        "loras": loras,
    }


def resolve_lora_preview(relative_path: str) -> Path:
    """Return the preview image path for a LoRA, if one exists."""
    info = resolve_lora_info(relative_path)
    preview = _as_text(info.get("preview"))
    if not preview:
        raise FileNotFoundError(f"No preview image for LoRA: {relative_path}")
    path = Path(preview).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Preview image not found: {preview}")
    roots = _lora_roots()
    if roots and not any(path.is_relative_to(root) for root in roots):
        raise ValueError("Preview image is outside configured LoRA folders.")
    return path


def card_from_lora(relative_path: str) -> dict[str, Any]:
    """Build a style-card mapping prefilled from an existing LoRA."""
    info = resolve_lora_info(relative_path)
    stem = _as_text(info.get("stem"))
    return {
        "id": stem,
        "name": _as_text(info.get("name")) or stem,
        "lora": stem,
        "creator": _as_text(info.get("creator")),
        "path": _as_text(info.get("path")),
        "trigger": _as_text(info.get("trigger")),
        "preview": _as_text(info.get("preview")),
        "weight": 1.0,
        "tags": [],
        "notes": "",
        "folder": _as_text(info.get("creator")),
        "filename": f"{stem}.yaml" if stem else "new_style.yaml",
    }
