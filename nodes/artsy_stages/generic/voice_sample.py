"""Load, process, and save voice reference clips from the configured source folder."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from ..shared.audio_io import ensure_mono, list_media_files, load_audio_file, write_audio_file
from ..shared.audio_process import compress_and_maximize, denoise_audio
from ..shared.config import get_source_root, resolve_voice_sample_path

UNSAFE_SEGMENT = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')
VOICE_FORMATS = ("flac", "wav", "mp3")
PLACEHOLDER_FILE = "(add media under source_root in config.yaml)"


def _as_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _as_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value in (None, ""):
        return default
    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "on"}:
        return True
    if text in {"0", "false", "no", "off"}:
        return False
    return default


def sanitize_sample_name(value: str, fallback: str = "sample") -> str:
    text = UNSAFE_SEGMENT.sub("_", _as_text(value)).replace(" ", "_")
    text = re.sub(r"_+", "_", text).strip(" ._")
    return text or fallback


def _source_file_choices() -> list[str]:
    try:
        root = get_source_root(create=False)
    except (ValueError, OSError):
        return [PLACEHOLDER_FILE]
    files = list_media_files(root)
    return files or [PLACEHOLDER_FILE]


def _resolve_source_path(relative_path: str) -> Path:
    text = _as_text(relative_path)
    if not text or text == PLACEHOLDER_FILE:
        raise ValueError("Choose a source audio or video file under paths.source_root in config.yaml.")
    root = get_source_root(create=False)
    candidate = (root / text.replace("\\", "/")).resolve()
    root_resolved = root.resolve()
    if candidate != root_resolved and root_resolved not in candidate.parents:
        raise ValueError("Source file must stay inside the configured source_root directory.")
    if not candidate.is_file():
        raise FileNotFoundError(f"Source file not found: {candidate}")
    return candidate


class LoadSourceMedia:
    """Load the audio track from a file under paths.source_root (audio or video)."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "source_file": (cls.list_files(), {"tooltip": "Relative path under source_root from config.yaml."}),
                "force_mono": ("BOOLEAN", {"default": True}),
            },
        }

    RETURN_TYPES = ("AUDIO",)
    RETURN_NAMES = ("audio",)
    FUNCTION = "load"
    CATEGORY = "artsy_stages/audio"

    @classmethod
    def list_files(cls) -> list[str]:
        return _source_file_choices()

    def load(self, source_file: str, force_mono: bool = True) -> tuple[dict]:
        audio = load_audio_file(_resolve_source_path(source_file))
        if force_mono:
            audio = ensure_mono(audio)
        return (audio,)

    @classmethod
    def IS_CHANGED(cls, source_file: str, **kwargs: Any) -> Any:
        try:
            return _resolve_source_path(source_file).stat().st_mtime
        except (OSError, ValueError):
            return float("nan")


class TrimAudioRange:
    """Cut audio to a time window using start and end timestamps in seconds."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "audio": ("AUDIO",),
                "time_from": ("FLOAT", {"default": 0.0, "min": 0.0, "max": 86400.0, "step": 0.01}),
                "time_to": (
                    "FLOAT",
                    {
                        "default": 0.0,
                        "min": 0.0,
                        "max": 86400.0,
                        "step": 0.01,
                        "tooltip": "End time in seconds. 0 = keep until the end of the clip.",
                    },
                ),
            },
        }

    RETURN_TYPES = ("AUDIO",)
    RETURN_NAMES = ("audio",)
    FUNCTION = "trim"
    CATEGORY = "artsy_stages/audio"

    def trim(self, audio: dict, time_from: float = 0.0, time_to: float = 0.0) -> tuple[dict]:
        waveform = audio["waveform"]
        sample_rate = int(audio["sample_rate"])
        length = int(waveform.shape[-1])
        start = int(round(max(0.0, float(time_from)) * sample_rate))
        if float(time_to) <= 0.0:
            end = length
        else:
            end = int(round(float(time_to) * sample_rate))
        start = max(0, min(start, length))
        end = max(0, min(end, length))
        if start >= end:
            raise ValueError("TrimAudioRange: time_from must be less than time_to (or use time_to=0 for the end).")
        return ({"waveform": waveform[..., start:end], "sample_rate": sample_rate},)


class DenoiseAudio:
    """Optional DeepFilterNet denoising (pip install deepfilternet)."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "audio": ("AUDIO",),
                "enabled": ("BOOLEAN", {"default": True}),
            },
        }

    RETURN_TYPES = ("AUDIO",)
    RETURN_NAMES = ("audio",)
    FUNCTION = "process"
    CATEGORY = "artsy_stages/audio"

    def process(self, audio: dict, enabled: bool = True) -> tuple[dict]:
        if not _as_bool(enabled):
            return (audio,)
        return (denoise_audio(audio),)


class CompressMaximizeAudio:
    """Optional dynamics compression and peak maximize for voice clarity."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "audio": ("AUDIO",),
                "enabled": ("BOOLEAN", {"default": True}),
                "threshold_db": ("FLOAT", {"default": -20.0, "min": -60.0, "max": 0.0, "step": 0.5}),
                "ratio": ("FLOAT", {"default": 4.0, "min": 1.0, "max": 20.0, "step": 0.5}),
                "makeup_db": ("FLOAT", {"default": 6.0, "min": 0.0, "max": 24.0, "step": 0.5}),
                "ceiling_db": ("FLOAT", {"default": -1.0, "min": -12.0, "max": 0.0, "step": 0.1}),
            },
        }

    RETURN_TYPES = ("AUDIO",)
    RETURN_NAMES = ("audio",)
    FUNCTION = "process"
    CATEGORY = "artsy_stages/audio"

    def process(
        self,
        audio: dict,
        enabled: bool = True,
        threshold_db: float = -20.0,
        ratio: float = 4.0,
        makeup_db: float = 6.0,
        ceiling_db: float = -1.0,
    ) -> tuple[dict]:
        if not _as_bool(enabled):
            return (audio,)
        return (
            compress_and_maximize(
                audio,
                threshold_db=float(threshold_db),
                ratio=float(ratio),
                makeup_db=float(makeup_db),
                ceiling_db=float(ceiling_db),
            ),
        )


class ResolveVoiceSamplePath:
    """Resolve source_samples/<name> under paths.source_root from config.yaml."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "sample_name": ("STRING", {"default": "voice_sample", "multiline": False}),
                "format": (list(VOICE_FORMATS), {"default": "flac"}),
            },
        }

    RETURN_TYPES = ("STRING", "STRING")
    RETURN_NAMES = ("directory", "file_path")
    FUNCTION = "resolve"
    CATEGORY = "artsy_stages/audio"

    def resolve(self, sample_name: str, format: str = "flac") -> tuple[str, str]:
        directory, file_path = resolve_voice_sample_path(sample_name, format=format)
        return (str(directory), str(file_path))


class SaveVoiceSample:
    """Write processed audio to source_samples/<name> under source_root."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "audio": ("AUDIO",),
                "sample_name": ("STRING", {"default": "voice_sample", "multiline": False}),
                "format": (list(VOICE_FORMATS), {"default": "flac"}),
            },
            "optional": {
                "directory": ("STRING", {"default": "", "forceInput": True}),
                "file_path": ("STRING", {"default": "", "forceInput": True}),
            },
        }

    RETURN_TYPES = ("AUDIO", "STRING")
    RETURN_NAMES = ("audio", "saved_path")
    FUNCTION = "save"
    CATEGORY = "artsy_stages/audio"
    OUTPUT_NODE = True

    def save(
        self,
        audio: dict,
        sample_name: str,
        format: str = "flac",
        directory: str = "",
        file_path: str = "",
    ) -> dict[str, Any]:
        if _as_text(file_path):
            target = Path(_as_text(file_path))
        else:
            _, target = resolve_voice_sample_path(sample_name, format=format)
        write_audio_file(audio, target, format_name=format)
        saved = str(target)
        return {
            "ui": {"text": [saved]},
            "result": (audio, saved),
        }


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_LoadSourceMedia": LoadSourceMedia,
    "ArtsyStages_TrimAudioRange": TrimAudioRange,
    "ArtsyStages_DenoiseAudio": DenoiseAudio,
    "ArtsyStages_CompressMaximizeAudio": CompressMaximizeAudio,
    "ArtsyStages_ResolveVoiceSamplePath": ResolveVoiceSamplePath,
    "ArtsyStages_SaveVoiceSample": SaveVoiceSample,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_LoadSourceMedia": "Load Source Media",
    "ArtsyStages_TrimAudioRange": "Trim Audio Range",
    "ArtsyStages_DenoiseAudio": "Denoise Audio (AI)",
    "ArtsyStages_CompressMaximizeAudio": "Compress And Maximize Audio",
    "ArtsyStages_ResolveVoiceSamplePath": "Resolve Voice Sample Path",
    "ArtsyStages_SaveVoiceSample": "Save Voice Sample",
}