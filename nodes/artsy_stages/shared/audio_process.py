"""Optional denoise and dynamics processing for voice samples."""

from __future__ import annotations

import logging
import math
from typing import Any, Literal

import torch

logger = logging.getLogger("artsy_stages.audio")

_DF_CACHE: tuple[Any, Any] | None = None
DENOISE_METHODS = ("auto", "noisereduce", "deepfilter")
NORMALIZE_MODES = ("peak", "rms")
VOICE_LOUDNESS_PRESETS = ("quiet_reference", "balanced", "aggressive")


def _resample(audio: dict, target_rate: int) -> dict:
    import comfy.audio

    waveform = audio["waveform"]
    rate = int(audio["sample_rate"])
    if rate == target_rate:
        return audio
    return {"waveform": comfy.audio.resample(waveform, rate, target_rate), "sample_rate": target_rate}


def _deepfilter_available() -> bool:
    try:
        from df.enhance import enhance, init_df  # noqa: F401
    except ImportError:
        return False
    return True


def _denoise_deepfilter(audio: dict) -> dict:
    from df.enhance import enhance, init_df

    global _DF_CACHE
    if _DF_CACHE is None:
        model, state, _ = init_df()
        _DF_CACHE = (model, state)
    model, state = _DF_CACHE
    working = _resample(audio, 48_000)
    waveform = working["waveform"][0]
    if waveform.shape[0] > 1:
        waveform = waveform.mean(dim=0, keepdim=True)
    enhanced = enhance(model, state, waveform.squeeze(0).cpu().numpy(), atten_lim_db=30.0)
    out = torch.from_numpy(enhanced).float().unsqueeze(0).unsqueeze(0)
    result = {"waveform": out, "sample_rate": 48_000}
    target = int(audio["sample_rate"])
    if target != 48_000:
        result = _resample(result, target)
    return result


def _denoise_noisereduce(audio: dict, *, prop_decrease: float = 0.85) -> dict:
    try:
        import noisereduce as nr
    except ImportError as exc:
        raise ImportError(
            "Install noisereduce for AI denoise: pip install noisereduce "
            "(or install deepfilterlib wheels for DeepFilterNet on Windows)."
        ) from exc
    waveform = audio["waveform"].detach().cpu()
    sample_rate = int(audio["sample_rate"])
    channels: list[torch.Tensor] = []
    for channel in waveform[0]:
        reduced = nr.reduce_noise(
            y=channel.numpy(),
            sr=sample_rate,
            stationary=False,
            prop_decrease=float(prop_decrease),
        )
        channels.append(torch.from_numpy(reduced).float())
    if not channels:
        return audio
    stacked = torch.stack(channels, dim=0).unsqueeze(0)
    return {"waveform": stacked, "sample_rate": sample_rate}


def denoise_audio(audio: dict, method: str = "auto", *, prop_decrease: float = 0.85) -> dict:
    """Denoise using DeepFilterNet when available, otherwise noisereduce."""
    mode: Literal["auto", "noisereduce", "deepfilter"] = (
        method if method in DENOISE_METHODS else "auto"
    )
    if mode == "deepfilter":
        return _denoise_deepfilter(audio)
    if mode == "noisereduce":
        return _denoise_noisereduce(audio, prop_decrease=prop_decrease)
    if _deepfilter_available():
        try:
            return _denoise_deepfilter(audio)
        except Exception as exc:
            logger.warning("DeepFilterNet failed (%s); falling back to noisereduce.", exc)
    return _denoise_noisereduce(audio, prop_decrease=prop_decrease)


def _db_to_linear(db: float) -> float:
    return float(10 ** (db / 20.0))


def linear_to_db(linear: float) -> float:
    return float(20.0 * math.log10(max(float(linear), 1e-10)))


def measure_levels(audio: dict) -> tuple[float, float]:
    """Return (peak_dbfs, rms_dbfs) for batch item 0."""
    waveform = audio["waveform"]
    if waveform.numel() == 0:
        return (-math.inf, -math.inf)
    clip = waveform[0]
    peak = clip.abs().amax().item()
    rms = clip.pow(2).mean().sqrt().item()
    return (linear_to_db(peak), linear_to_db(rms))


def apply_gain_db(audio: dict, gain_db: float) -> dict:
    gain = _db_to_linear(gain_db)
    waveform = audio["waveform"] * gain
    return {"waveform": waveform, "sample_rate": audio["sample_rate"]}


def _envelope_follower(abs_wave: torch.Tensor, kernel: int) -> torch.Tensor:
    kernel = max(1, int(kernel))
    if kernel <= 1 or abs_wave.shape[-1] < kernel:
        return abs_wave
    envelope = torch.nn.functional.avg_pool1d(abs_wave, kernel_size=kernel, stride=1, padding=kernel // 2)
    return envelope[..., : abs_wave.shape[-1]]


def _release_kernel_size(sample_rate: int, release_ms: float) -> int:
    ms = max(1.0, float(release_ms))
    return max(1, int(round(int(sample_rate) * ms / 1000.0)))


def normalize_audio(
    audio: dict,
    *,
    mode: str = "peak",
    target_db: float = -12.0,
    max_boost_db: float = 24.0,
    max_cut_db: float = 24.0,
) -> tuple[dict, float]:
    """Scale audio toward target_dbfs (peak or RMS). Returns (audio, applied_gain_db)."""
    waveform = audio["waveform"].clone()
    if waveform.numel() == 0:
        return (audio, 0.0)
    norm_mode = mode if mode in NORMALIZE_MODES else "peak"
    clip = waveform[0]
    if norm_mode == "rms":
        level = clip.pow(2).mean().sqrt().item()
    else:
        level = clip.abs().amax().item()
    if level <= 1e-10:
        return (audio, 0.0)
    current_db = linear_to_db(level)
    desired_gain_db = float(target_db) - current_db
    desired_gain_db = max(-float(max_cut_db), min(float(max_boost_db), desired_gain_db))
    gain = _db_to_linear(desired_gain_db)
    return ({"waveform": waveform * gain, "sample_rate": audio["sample_rate"]}, desired_gain_db)


def compress_audio(
    audio: dict,
    *,
    threshold_db: float = -20.0,
    ratio: float = 4.0,
    makeup_db: float = 6.0,
    release_ms: float = 50.0,
) -> dict:
    """Downward compressor with envelope follower."""
    waveform = audio["waveform"].clone()
    if waveform.numel() == 0:
        return audio
    sample_rate = int(audio["sample_rate"])
    threshold = _db_to_linear(threshold_db)
    makeup = _db_to_linear(makeup_db)
    ratio_val = max(1.0, float(ratio))
    abs_wave = waveform.abs()
    kernel = _release_kernel_size(sample_rate, release_ms)
    envelope = _envelope_follower(abs_wave, kernel)
    over = torch.clamp(envelope - threshold, min=0.0)
    gain_reduction = 1.0 / (1.0 + over * (ratio_val - 1.0) / max(threshold, 1e-6))
    processed = waveform * gain_reduction * makeup
    return {"waveform": processed, "sample_rate": sample_rate}


def limit_peak(audio: dict, *, ceiling_db: float = -1.0, lookahead_ms: float = 0.0) -> dict:
    """Peak limiter: scale so the signal does not exceed ceiling_dbfs."""
    waveform = audio["waveform"].clone()
    if waveform.numel() == 0:
        return audio
    ceiling = _db_to_linear(ceiling_db)
    sample_rate = int(audio["sample_rate"])
    working = waveform
    lookahead = max(0.0, float(lookahead_ms))
    if lookahead > 0.0:
        kernel = _release_kernel_size(sample_rate, lookahead)
        working = _envelope_follower(waveform.abs(), kernel)
    peak = working.amax().item() if lookahead > 0.0 else waveform.abs().amax().item()
    if peak <= 1e-8:
        return audio
    scale = min(1.0, ceiling / peak)
    if scale >= 1.0:
        return audio
    return {"waveform": waveform * scale, "sample_rate": sample_rate}


def compress_and_maximize(
    audio: dict,
    *,
    threshold_db: float = -20.0,
    ratio: float = 4.0,
    makeup_db: float = 6.0,
    ceiling_db: float = -1.0,
    release_ms: float = 50.0,
) -> dict:
    """Apply compression followed by peak limiting (legacy combined helper)."""
    compressed = compress_audio(
        audio,
        threshold_db=threshold_db,
        ratio=ratio,
        makeup_db=makeup_db,
        release_ms=release_ms,
    )
    return limit_peak(compressed, ceiling_db=ceiling_db)


def voice_loudness(
    audio: dict,
    preset: str = "balanced",
    *,
    gain_db: float = 0.0,
    normalize_mode: str = "peak",
    target_db: float = -14.0,
    max_boost_db: float = 24.0,
    threshold_db: float = -24.0,
    ratio: float = 4.0,
    makeup_db: float = 4.0,
    release_ms: float = 50.0,
    ceiling_db: float = -1.0,
) -> dict:
    """Preset chain: gain → normalize → compress → limit."""
    name = preset if preset in VOICE_LOUDNESS_PRESETS else "balanced"
    if name == "quiet_reference":
        if abs(float(gain_db)) < 1e-6:
            gain_db = 8.0
        threshold_db = -28.0
        makeup_db = 6.0
        target_db = -14.0
    elif name == "aggressive":
        target_db = -10.0
        ratio = max(float(ratio), 5.0)
        makeup_db = max(float(makeup_db), 6.0)
    elif name == "balanced":
        target_db = -14.0
        threshold_db = -24.0
    stepped = apply_gain_db(audio, gain_db)
    stepped, _ = normalize_audio(
        stepped,
        mode=normalize_mode,
        target_db=target_db,
        max_boost_db=max_boost_db,
    )
    stepped = compress_audio(
        stepped,
        threshold_db=threshold_db,
        ratio=ratio,
        makeup_db=makeup_db,
        release_ms=release_ms,
    )
    return limit_peak(stepped, ceiling_db=ceiling_db)