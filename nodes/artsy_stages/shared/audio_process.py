"""Optional denoise and dynamics processing for voice samples."""

from __future__ import annotations

import logging
from typing import Any

import torch

logger = logging.getLogger("artsy_stages.audio")

_DF_CACHE: tuple[Any, Any] | None = None


def _resample(audio: dict, target_rate: int) -> dict:
    import comfy.audio

    waveform = audio["waveform"]
    rate = int(audio["sample_rate"])
    if rate == target_rate:
        return audio
    return {"waveform": comfy.audio.resample(waveform, rate, target_rate), "sample_rate": target_rate}


def denoise_audio(audio: dict) -> dict:
    """Run DeepFilterNet when the deepfilternet package is installed."""
    try:
        from df.enhance import enhance, init_df
    except ImportError as exc:
        raise ImportError(
            "Install DeepFilterNet for AI denoise: pip install deepfilternet"
        ) from exc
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


def _db_to_linear(db: float) -> float:
    return float(10 ** (db / 20.0))


def compress_and_maximize(
    audio: dict,
    *,
    threshold_db: float = -20.0,
    ratio: float = 4.0,
    makeup_db: float = 6.0,
    ceiling_db: float = -1.0,
) -> dict:
    """Apply a simple compressor followed by peak normalization."""
    waveform = audio["waveform"].clone()
    if waveform.numel() == 0:
        return audio
    threshold = _db_to_linear(threshold_db)
    makeup = _db_to_linear(makeup_db)
    ceiling = _db_to_linear(ceiling_db)
    abs_wave = waveform.abs()
    kernel = 512
    if abs_wave.shape[-1] >= kernel:
        envelope = torch.nn.functional.avg_pool1d(abs_wave, kernel_size=kernel, stride=1, padding=kernel // 2)
        envelope = envelope[..., : abs_wave.shape[-1]]
    else:
        envelope = abs_wave
    over = torch.clamp(envelope - threshold, min=0.0)
    gain_reduction = 1.0 / (1.0 + over * (ratio - 1.0) / max(threshold, 1e-6))
    processed = waveform * gain_reduction * makeup
    peak = processed.abs().amax().item()
    if peak > 1e-8:
        processed = processed * min(1.0, ceiling / peak)
    return {"waveform": processed, "sample_rate": audio["sample_rate"]}