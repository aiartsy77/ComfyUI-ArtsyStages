"""Composable gain, normalize, compress, and limit nodes for ComfyUI AUDIO."""

from __future__ import annotations

from typing import Any

from ..shared.audio_process import (
    NORMALIZE_MODES,
    VOICE_LOUDNESS_PRESETS,
    apply_gain_db,
    compress_audio,
    limit_peak,
    measure_levels,
    normalize_audio,
    voice_loudness,
)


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


class AudioGain:
    """Apply constant gain in dB."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "audio": ("AUDIO",),
                "enabled": ("BOOLEAN", {"default": True}),
                "gain_db": (
                    "FLOAT",
                    {
                        "default": 0.0,
                        "min": -48.0,
                        "max": 48.0,
                        "step": 0.5,
                        "tooltip": "Boost quiet voice clips before normalize/compress (e.g. +6 to +12 dB).",
                    },
                ),
            },
        }

    RETURN_TYPES = ("AUDIO",)
    RETURN_NAMES = ("audio",)
    FUNCTION = "process"
    CATEGORY = "artsy_stages/audio"

    def process(self, audio: dict, enabled: bool = True, gain_db: float = 0.0) -> tuple[dict]:
        if not _as_bool(enabled) or abs(float(gain_db)) < 1e-6:
            return (audio,)
        return (apply_gain_db(audio, float(gain_db)),)


class NormalizeAudio:
    """Scale peak or RMS to a target level with optional boost/cut limits."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "audio": ("AUDIO",),
                "enabled": ("BOOLEAN", {"default": True}),
                "mode": (list(NORMALIZE_MODES), {"default": "peak"}),
                "target_db": (
                    "FLOAT",
                    {
                        "default": -12.0,
                        "min": -48.0,
                        "max": 0.0,
                        "step": 0.5,
                        "tooltip": "Target peak or RMS level in dBFS.",
                    },
                ),
                "max_boost_db": (
                    "FLOAT",
                    {
                        "default": 24.0,
                        "min": 0.0,
                        "max": 48.0,
                        "step": 1.0,
                        "tooltip": "Cap gain applied to nearly silent clips (limits noise blow-up).",
                    },
                ),
                "max_cut_db": (
                    "FLOAT",
                    {
                        "default": 24.0,
                        "min": 0.0,
                        "max": 48.0,
                        "step": 1.0,
                    },
                ),
            },
        }

    RETURN_TYPES = ("AUDIO", "FLOAT")
    RETURN_NAMES = ("audio", "applied_gain_db")
    FUNCTION = "process"
    CATEGORY = "artsy_stages/audio"

    def process(
        self,
        audio: dict,
        enabled: bool = True,
        mode: str = "peak",
        target_db: float = -12.0,
        max_boost_db: float = 24.0,
        max_cut_db: float = 24.0,
    ) -> tuple[dict, float]:
        if not _as_bool(enabled):
            return (audio, 0.0)
        result, applied = normalize_audio(
            audio,
            mode=mode,
            target_db=float(target_db),
            max_boost_db=float(max_boost_db),
            max_cut_db=float(max_cut_db),
        )
        return (result, applied)


class CompressAudio:
    """Reduce dynamic range with a simple envelope compressor."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "audio": ("AUDIO",),
                "enabled": ("BOOLEAN", {"default": True}),
                "threshold_db": ("FLOAT", {"default": -24.0, "min": -60.0, "max": 0.0, "step": 0.5}),
                "ratio": ("FLOAT", {"default": 4.0, "min": 1.0, "max": 20.0, "step": 0.5}),
                "makeup_db": ("FLOAT", {"default": 4.0, "min": 0.0, "max": 24.0, "step": 0.5}),
                "release_ms": (
                    "FLOAT",
                    {
                        "default": 50.0,
                        "min": 5.0,
                        "max": 500.0,
                        "step": 5.0,
                        "tooltip": "Envelope release time in milliseconds.",
                    },
                ),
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
        threshold_db: float = -24.0,
        ratio: float = 4.0,
        makeup_db: float = 4.0,
        release_ms: float = 50.0,
    ) -> tuple[dict]:
        if not _as_bool(enabled):
            return (audio,)
        return (
            compress_audio(
                audio,
                threshold_db=float(threshold_db),
                ratio=float(ratio),
                makeup_db=float(makeup_db),
                release_ms=float(release_ms),
            ),
        )


class LimitAudio:
    """Peak limiter / maximizer ceiling."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "audio": ("AUDIO",),
                "enabled": ("BOOLEAN", {"default": True}),
                "ceiling_db": ("FLOAT", {"default": -1.0, "min": -12.0, "max": 0.0, "step": 0.1}),
                "lookahead_ms": (
                    "FLOAT",
                    {
                        "default": 0.0,
                        "min": 0.0,
                        "max": 20.0,
                        "step": 0.5,
                        "tooltip": "Optional smoothing window for peak detection (not true lookahead).",
                    },
                ),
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
        ceiling_db: float = -1.0,
        lookahead_ms: float = 0.0,
    ) -> tuple[dict]:
        if not _as_bool(enabled):
            return (audio,)
        return (limit_peak(audio, ceiling_db=float(ceiling_db), lookahead_ms=float(lookahead_ms)),)


class MeasureAudioLevels:
    """Pass-through audio with peak and RMS levels in dBFS."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {"required": {"audio": ("AUDIO",)}}

    RETURN_TYPES = ("AUDIO", "FLOAT", "FLOAT")
    RETURN_NAMES = ("audio", "peak_db", "rms_db")
    FUNCTION = "process"
    CATEGORY = "artsy_stages/audio"

    def process(self, audio: dict) -> tuple[dict, float, float]:
        peak_db, rms_db = measure_levels(audio)
        return (audio, peak_db, rms_db)


class VoiceLoudness:
    """One-shot gain → normalize → compress → limit tuned for voice samples."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "audio": ("AUDIO",),
                "enabled": ("BOOLEAN", {"default": True}),
                "preset": (list(VOICE_LOUDNESS_PRESETS), {"default": "quiet_reference"}),
                "gain_db": (
                    "FLOAT",
                    {
                        "default": 0.0,
                        "min": -24.0,
                        "max": 24.0,
                        "step": 0.5,
                        "tooltip": "Extra gain before the chain; quiet_reference uses +8 dB when left at 0.",
                    },
                ),
                "ceiling_db": ("FLOAT", {"default": -1.0, "min": -6.0, "max": 0.0, "step": 0.1}),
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
        preset: str = "quiet_reference",
        gain_db: float = 0.0,
        ceiling_db: float = -1.0,
    ) -> tuple[dict]:
        if not _as_bool(enabled):
            return (audio,)
        return (
            voice_loudness(
                audio,
                preset=preset,
                gain_db=float(gain_db),
                ceiling_db=float(ceiling_db),
            ),
        )


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_AudioGain": AudioGain,
    "ArtsyStages_NormalizeAudio": NormalizeAudio,
    "ArtsyStages_CompressAudio": CompressAudio,
    "ArtsyStages_LimitAudio": LimitAudio,
    "ArtsyStages_MeasureAudioLevels": MeasureAudioLevels,
    "ArtsyStages_VoiceLoudness": VoiceLoudness,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_AudioGain": "Audio Gain (dB)",
    "ArtsyStages_NormalizeAudio": "Normalize Audio",
    "ArtsyStages_CompressAudio": "Compress Audio",
    "ArtsyStages_LimitAudio": "Limit / Maximize Audio",
    "ArtsyStages_MeasureAudioLevels": "Measure Audio Levels",
    "ArtsyStages_VoiceLoudness": "Voice Loudness (preset)",
}