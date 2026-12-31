"""Voice sample cards: YAML metadata linking audio paths to transcripts."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import yaml

from ..shared.audio_io import ensure_mono, load_audio_file
from ..shared.config import PACK_ROOT, get_configured_dir, get_path_setting, get_source_root
from ..shared.favorites import (
    GENERIC_FAVORITES_STORE,
    card_favorites_json_path,
    path_is_favorite,
    resolve_favorites_json_path,
    update_favorite_paths,
)

CARD_EXTENSIONS = {".yaml", ".yml"}
VOICE_FAVORITES_FILE = "voice_card_favorites.json"
GENDERS = ("male", "female")
SAMPLE_KINDS = ("source", "cloned", "generated")
_SAFE_SEGMENT = re.compile(r"[^A-Za-z0-9._ -]+")
_SAFE_ID = re.compile(r"[^A-Za-z0-9._-]+")

VOICE_CARD_TEMPLATE: dict[str, Any] = {
    "id": "",
    "character": "",
    "project": "",
    "gender": "female",
    "sample_kind": "source",
    "audio": "",
    "transcript": "",
    "tags": [],
    "notes": "",
}


def _as_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _as_str_list(value: Any) -> list[str]:
    items: list[str] = []
    if isinstance(value, str):
        raw_items = [part.strip() for part in value.replace("\n", ",").split(",")]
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
    return path.resolve().relative_to(root.resolve()).as_posix()


def get_voice_cards_dir() -> Path:
    return get_configured_dir("voice_cards")


def get_voice_cards_path_setting() -> str:
    return get_path_setting("voice_cards")


def sanitize_card_id(value: str) -> str:
    cleaned = _SAFE_ID.sub("_", (value or "").strip()).strip(" ._")
    if not cleaned:
        raise ValueError("Card id is empty.")
    return cleaned


def sanitize_folder_segment(value: str, *, label: str) -> str:
    cleaned = _SAFE_SEGMENT.sub("_", (value or "").strip()).strip(" ._")
    cleaned = re.sub(r"_+", "_", cleaned)
    if not cleaned:
        raise ValueError(f"{label} is empty.")
    return cleaned


def location_from_card_path(relative_path: str) -> tuple[str, str]:
    """Return (project, character) inferred from cards/voices/<project>/<character>/id.yaml."""
    segments = [
        part
        for part in Path((relative_path or "").replace("\\", "/")).parent.as_posix().split("/")
        if part and part != "."
    ]
    if not segments:
        return "", ""
    if len(segments) == 1:
        return "", segments[0]
    return segments[0], segments[-1]


def voice_card_relative_path(*, character: str, card_id: str, project: str = "") -> str:
    ident = sanitize_card_id(card_id)
    char = sanitize_folder_segment(character, label="Character name")
    folder_parts: list[str] = []
    project_text = _as_text(project)
    if project_text:
        folder_parts.append(sanitize_folder_segment(project_text, label="Project folder"))
    folder_parts.append(char)
    folder = "/".join(folder_parts)
    return normalize_relative_card_path(f"{ident}.yaml", folder=folder)


def normalize_relative_card_path(raw_name: str, *, folder: str = "") -> str:
    raw_name = (raw_name or "").replace("\\", "/").strip().strip("/")
    if not raw_name:
        raise ValueError("Voice card path is empty.")
    stem = Path(raw_name).stem
    suffix = Path(raw_name).suffix.lower() or ".yaml"
    if suffix not in CARD_EXTENSIONS:
        raise ValueError("Voice cards must use a .yaml or .yml extension.")
    safe_stem = _SAFE_SEGMENT.sub("_", stem).strip(" ._")
    if not safe_stem:
        raise ValueError("Voice card filename is invalid.")
    parts: list[str] = []
    for segment in (folder or "").replace("\\", "/").split("/"):
        cleaned = _SAFE_SEGMENT.sub("_", segment.strip()).strip(" ._")
        if cleaned in {"", ".", ".."}:
            continue
        parts.append(cleaned)
    parts.append(f"{safe_stem}{suffix}")
    return "/".join(parts)


def storage_audio_path(raw: str) -> str:
    """Store audio as a path relative to source_root when possible."""
    text = _as_text(raw)
    if not text:
        raise ValueError("audio_path is empty.")
    path = Path(text).expanduser()
    resolved = path.resolve() if path.exists() else path
    source_root = get_source_root(create=False).resolve()
    try:
        return resolved.relative_to(source_root).as_posix()
    except ValueError:
        pass
    try:
        return resolved.relative_to(PACK_ROOT.resolve()).as_posix()
    except ValueError:
        return str(resolved).replace("\\", "/")


def resolve_audio_path_from_card(stored: str) -> Path:
    """Resolve an audio path from a card field (relative to source_root or pack)."""
    text = _as_text(stored).replace("\\", "/")
    if not text:
        raise ValueError("Voice card audio path is empty.")
    candidate = Path(text).expanduser()
    if candidate.is_absolute():
        return candidate.resolve() if candidate.exists() else candidate
    source_root = get_source_root(create=False)
    audio = (source_root / text).resolve()
    if audio.is_file():
        return audio
    pack_audio = (PACK_ROOT / text.lstrip("/\\")).resolve()
    if pack_audio.is_file():
        return pack_audio
    return audio


def resolve_voice_card_path(relative_path: str, *, must_exist: bool = True) -> Path:
    raw = (relative_path or "").strip().replace("\\", "/")
    if not raw:
        raise ValueError("Voice card path is empty.")
    cards_dir = get_voice_cards_dir().resolve()
    card_path = (cards_dir / raw).resolve()
    if not card_path.is_relative_to(cards_dir):
        raise ValueError(f"Voice card path escapes the cards directory: {raw}")
    if card_path.suffix.lower() not in CARD_EXTENSIONS:
        raise ValueError("Voice cards must use a .yaml or .yml extension.")
    if must_exist and not card_path.is_file():
        raise FileNotFoundError(f"Voice card not found: {raw}")
    return card_path


def list_voice_card_files() -> list[str]:
    directory = get_voice_cards_dir().resolve()
    names = [
        _posix_relative(path, directory)
        for path in directory.rglob("*")
        if path.is_file() and path.suffix.lower() in CARD_EXTENSIONS
    ]
    names.sort(key=str.lower)
    return names


def load_favorite_paths() -> set[str]:
    path = resolve_favorites_json_path(GENERIC_FAVORITES_STORE, VOICE_FAVORITES_FILE)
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
    path = card_favorites_json_path(GENERIC_FAVORITES_STORE, VOICE_FAVORITES_FILE)
    path.parent.mkdir(parents=True, exist_ok=True)
    ordered = sorted(paths, key=str.lower)
    path.write_text(json.dumps(ordered, indent=2) + "\n", encoding="utf-8")


def set_voice_card_favorite(relative_path: str, favorite: bool) -> bool:
    resolve_voice_card_path(relative_path)
    stored = relative_path.replace("\\", "/")
    favorites = update_favorite_paths(
        load_favorite_paths(),
        stored=stored,
        relative_path=relative_path,
        favorite=favorite,
    )
    save_favorite_paths(favorites)
    return path_is_favorite(stored, favorites)


def summarize_voice_card(relative_path: str) -> dict[str, Any]:
    folder = str(Path(relative_path).parent.as_posix())
    if folder == ".":
        folder = ""
    path_project, path_character = location_from_card_path(relative_path)
    summary: dict[str, Any] = {
        "path": relative_path.replace("\\", "/"),
        "filename": Path(relative_path).name,
        "folder": folder,
        "id": Path(relative_path).stem,
        "character": path_character,
        "project": path_project,
        "gender": "",
        "sample_kind": "source",
        "audio": "",
        "transcript": "",
        "tags": [],
        "notes": "",
        "card_mtime": 0.0,
        "audio_mtime": 0.0,
        "error": "",
    }
    try:
        card_path = resolve_voice_card_path(relative_path)
        summary["card_mtime"] = float(card_path.stat().st_mtime)
        card = load_voice_card(relative_path)
        summary.update(
            {
                "id": card["id"],
                "character": card.get("character") or path_character,
                "project": card.get("project") or path_project,
                "gender": card["gender"],
                "sample_kind": card["sample_kind"],
                "audio": card["audio"],
                "transcript": card["transcript"],
                "tags": card.get("tags") or [],
                "notes": card.get("notes") or "",
            }
        )
        audio_path = resolve_audio_path_from_card(card["audio"])
        if audio_path.is_file():
            summary["audio_mtime"] = float(audio_path.stat().st_mtime)
    except (OSError, ValueError) as exc:
        summary["error"] = str(exc)
    return summary


def _build_voice_catalog() -> dict[str, Any]:
    return {
        "directory": str(get_voice_cards_dir()),
        "configured_path": get_voice_cards_path_setting(),
        "config_file": str(PACK_ROOT / "config.yaml"),
        "cards": [summarize_voice_card(path) for path in list_voice_card_files()],
    }


def list_voice_cards(*, refresh: bool = False) -> dict[str, Any]:
    from ..shared.card_catalog_cache import cached_catalog_list

    return cached_catalog_list(
        "voice_cards",
        refresh=refresh,
        build=_build_voice_catalog,
        load_favorites=load_favorite_paths,
    )


def resolve_voice_card_audio_file(relative_path: str) -> Path:
    card = load_voice_card(relative_path)
    audio_path = resolve_audio_path_from_card(card["audio"])
    if not audio_path.is_file():
        raise FileNotFoundError(f"Voice sample audio not found: {audio_path}")
    return audio_path


def normalize_voice_card(card: dict[str, Any] | None, *, fallback_id: str = "", relative_path: str = "") -> dict[str, Any]:
    raw = card if isinstance(card, dict) else {}
    ident = sanitize_card_id(_as_text(raw.get("id")) or fallback_id)
    path_project, path_character = location_from_card_path(relative_path)
    character = _as_text(raw.get("character")) or path_character
    project = _as_text(raw.get("project")) or path_project
    gender = _as_text(raw.get("gender")).lower()
    if gender not in GENDERS:
        gender = "female"
    sample_kind = _as_text(raw.get("sample_kind")).lower()
    if sample_kind not in SAMPLE_KINDS:
        sample_kind = "source"
    return {
        "id": ident,
        "character": character,
        "project": project,
        "gender": gender,
        "sample_kind": sample_kind,
        "audio": _as_text(raw.get("audio")).replace("\\", "/"),
        "transcript": _as_text(raw.get("transcript")),
        "tags": _as_str_list(raw.get("tags")),
        "notes": _as_text(raw.get("notes")),
    }


def validate_voice_card(card: dict[str, Any], *, relative_path: str = "") -> dict[str, Any]:
    normalized = normalize_voice_card(card, fallback_id=Path(relative_path).stem, relative_path=relative_path)
    if not normalized["id"]:
        normalized["id"] = sanitize_card_id(Path(relative_path).stem)
    if not normalized["audio"]:
        raise ValueError("Voice card needs an audio path.")
    if not normalized["transcript"]:
        raise ValueError("Voice card needs a transcript.")
    return normalized


def dump_voice_card(card: dict[str, Any]) -> str:
    payload = validate_voice_card(card)
    return yaml.dump(payload, sort_keys=False, allow_unicode=True).rstrip() + "\n"


def save_voice_card(
    relative_path: str,
    card: dict[str, Any],
    *,
    overwrite: bool = False,
) -> str:
    if not isinstance(card, dict):
        raise ValueError("Voice card data must be a mapping.")
    stored_path = relative_path.replace("\\", "/").strip().strip("/")
    normalized = validate_voice_card(card, relative_path=stored_path)
    card_path = resolve_voice_card_path(stored_path, must_exist=False)
    if card_path.exists() and not overwrite:
        raise FileExistsError(f"Voice card already exists: {stored_path}")
    card_path.parent.mkdir(parents=True, exist_ok=True)
    card_path.write_text(dump_voice_card(normalized), encoding="utf-8")
    return _posix_relative(card_path, get_voice_cards_dir())


def load_voice_card(relative_path: str) -> dict[str, Any]:
    card_path = resolve_voice_card_path(relative_path)
    with card_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise ValueError(f"Voice card must be a YAML mapping: {card_path}")
    return validate_voice_card(data, relative_path=_posix_relative(card_path, get_voice_cards_dir()))


def build_voice_card_payload(
    *,
    character: str,
    card_id: str,
    project: str,
    audio_path: str,
    transcript: str,
    gender: str,
    sample_kind: str,
    tags: str,
    notes: str = "",
) -> dict[str, Any]:
    relative = voice_card_relative_path(character=character, card_id=card_id, project=project)
    ident = sanitize_card_id(card_id)
    char = sanitize_folder_segment(character, label="Character name")
    project_text = _as_text(project)
    merged_tags = _as_str_list(tags)
    return validate_voice_card(
        {
            "id": ident,
            "character": char,
            "project": sanitize_folder_segment(project_text, label="Project folder") if project_text else "",
            "gender": gender,
            "sample_kind": sample_kind,
            "audio": storage_audio_path(audio_path),
            "transcript": transcript,
            "tags": merged_tags,
            "notes": _as_text(notes),
        },
        relative_path=relative,
    )


class SaveVoiceCard:
    """Write a voice sample card YAML (audio path, transcript, gender, tags)."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "audio_path": (
                    "STRING",
                    {
                        "default": "",
                        "forceInput": True,
                        "tooltip": "Path to the saved audio clip (e.g. from Save Voice Sample saved_path).",
                    },
                ),
                "transcript": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": True,
                        "tooltip": "Exact spoken lines in the sample.",
                    },
                ),
                "character": (
                    "STRING",
                    {
                        "default": "character",
                        "tooltip": "Character folder under cards/voices/ (and under project/ when set).",
                    },
                ),
                "card_id": (
                    "STRING",
                    {
                        "default": "sample",
                        "tooltip": "Sample id and YAML file name (e.g. normal → …/character/normal.yaml).",
                    },
                ),
                "gender": (
                    list(GENDERS),
                    {"default": "female", "tooltip": "Speaker gender for downstream voice templates."},
                ),
                "sample_kind": (
                    list(SAMPLE_KINDS),
                    {
                        "default": "source",
                        "tooltip": "source: recorded clip; cloned: AI voice clone; generated: other AI speech.",
                    },
                ),
                "tags": (
                    "STRING",
                    {
                        "default": "normal",
                        "multiline": False,
                        "tooltip": "Comma-separated delivery/style tags, e.g. whisper, normal, shouting, soft, excited.",
                    },
                ),
                "overwrite": ("BOOLEAN", {"default": False}),
            },
            "optional": {
                "project": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": False,
                        "tooltip": "Optional project folder: cards/voices/<project>/<character>/id.yaml",
                    },
                ),
                "notes": ("STRING", {"default": "", "multiline": True}),
            },
        }

    RETURN_TYPES = ("STRING", "STRING")
    RETURN_NAMES = ("card_path", "yaml")
    FUNCTION = "save"
    CATEGORY = "artsy_stages/audio"
    OUTPUT_NODE = True

    def save(
        self,
        audio_path: str,
        transcript: str,
        character: str,
        card_id: str,
        gender: str = "female",
        sample_kind: str = "source",
        tags: str = "normal",
        overwrite: bool = False,
        project: str = "",
        notes: str = "",
    ) -> dict[str, Any]:
        payload = build_voice_card_payload(
            character=character,
            card_id=card_id,
            project=project,
            audio_path=audio_path,
            transcript=transcript,
            gender=gender,
            sample_kind=sample_kind,
            tags=tags,
            notes=notes,
        )
        relative = voice_card_relative_path(character=character, card_id=card_id, project=project)
        saved = save_voice_card(relative, payload, overwrite=bool(overwrite))
        yaml_text = dump_voice_card(payload)
        from ..shared.card_catalog_cache import invalidate_catalog

        invalidate_catalog("voice_cards")
        return {
            "ui": {"text": [saved]},
            "result": (saved, yaml_text),
        }


class SelectVoiceCard:
    """Pick a voice card and load its audio clip plus transcript metadata."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "card": ("STRING", {"default": "", "multiline": False}),
                "force_mono": ("BOOLEAN", {"default": True}),
            },
        }

    RETURN_TYPES = ("AUDIO", "STRING", "STRING", "STRING", "STRING", "STRING", "STRING")
    RETURN_NAMES = ("audio", "transcript", "gender", "sample_kind", "character", "project", "card_path")
    FUNCTION = "select"
    CATEGORY = "artsy_stages/audio"

    def select(self, card: str, force_mono: bool = True) -> tuple[dict, str, str, str, str, str, str]:
        stored = card.replace("\\", "/")
        loaded = load_voice_card(stored)
        audio_path = resolve_audio_path_from_card(loaded["audio"])
        audio = load_audio_file(audio_path)
        if force_mono:
            audio = ensure_mono(audio)
        return (
            audio,
            loaded["transcript"],
            loaded["gender"],
            loaded["sample_kind"],
            loaded.get("character") or "",
            loaded.get("project") or "",
            stored,
        )

    @classmethod
    def IS_CHANGED(cls, card: str, force_mono: bool = True) -> float:
        stamp = 0.0
        try:
            stamp = max(stamp, float(resolve_voice_card_path(card).stat().st_mtime))
        except (OSError, ValueError):
            pass
        try:
            loaded = load_voice_card(card)
            audio_path = resolve_audio_path_from_card(loaded["audio"])
            if audio_path.is_file():
                stamp = max(stamp, float(audio_path.stat().st_mtime))
        except (OSError, ValueError):
            pass
        return stamp

    @classmethod
    def VALIDATE_INPUTS(cls, card: str, force_mono: bool = True) -> bool | str:
        try:
            resolve_voice_card_path(card)
            resolve_voice_card_audio_file(card)
        except (OSError, ValueError) as exc:
            return str(exc)
        return True


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_SaveVoiceCard": SaveVoiceCard,
    "ArtsyStages_SelectVoiceCard": SelectVoiceCard,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_SaveVoiceCard": "Save Voice Card",
    "ArtsyStages_SelectVoiceCard": "Select Voice Card",
}