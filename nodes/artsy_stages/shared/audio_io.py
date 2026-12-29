"""Load and save ComfyUI AUDIO dicts (waveform + sample_rate)."""

from __future__ import annotations

import logging
from io import BytesIO
from pathlib import Path

import av
import torch

logger = logging.getLogger("artsy_stages.audio")

AUDIO_EXTENSIONS = {
    ".wav",
    ".mp3",
    ".ogg",
    ".flac",
    ".aiff",
    ".aif",
    ".m4a",
    ".aac",
    ".wma",
}
VIDEO_EXTENSIONS = {
    ".mp4",
    ".mkv",
    ".mov",
    ".webm",
    ".avi",
    ".m4v",
    ".mpeg",
    ".mpg",
    ".wmv",
}
MEDIA_EXTENSIONS = AUDIO_EXTENSIONS | VIDEO_EXTENSIONS


def f32_pcm(wav: torch.Tensor) -> torch.Tensor:
    """Convert integer PCM to float32 in [-1, 1]."""
    if wav.dtype.is_floating_point:
        return wav
    if wav.dtype == torch.int16:
        return wav.float() / (2**15)
    if wav.dtype == torch.int32:
        return wav.float() / (2**31)
    raise ValueError(f"Unsupported wav dtype: {wav.dtype}")


def load_audio_file(filepath: Path) -> dict[str, torch.Tensor | int]:
    """Decode the audio track from an audio or video file."""
    with av.open(str(filepath)) as handle:
        if not handle.streams.audio:
            raise ValueError(f"No audio stream found in: {filepath.name}")
        stream = handle.streams.audio[0]
        sample_rate = int(stream.codec_context.sample_rate or 0)
        channels = int(stream.channels or 1)
        if sample_rate <= 0:
            raise ValueError(f"Could not read sample rate from: {filepath.name}")
        frames: list[torch.Tensor] = []
        for frame in handle.decode(audio=stream.index):
            buf = torch.from_numpy(frame.to_ndarray())
            if buf.shape[0] != channels:
                buf = buf.view(-1, channels).t()
            frames.append(buf)
        if not frames:
            raise ValueError(f"No audio frames decoded from: {filepath.name}")
        waveform = torch.cat(frames, dim=1)
        waveform = f32_pcm(waveform)
        return {"waveform": waveform.unsqueeze(0), "sample_rate": sample_rate}


def list_media_files(root: Path, *, recursive: bool = True) -> list[str]:
    """Return pack-relative-style paths for media files under root."""
    if not root.is_dir():
        return []
    paths: list[str] = []
    iterator = root.rglob("*") if recursive else root.iterdir()
    for item in iterator:
        if not item.is_file():
            continue
        if item.suffix.lower() not in MEDIA_EXTENSIONS:
            continue
        try:
            rel = item.relative_to(root).as_posix()
        except ValueError:
            rel = item.as_posix()
        paths.append(rel)
    return sorted(set(paths))


def ensure_mono(audio: dict) -> dict:
    """Downmix multi-channel audio to mono."""
    waveform = audio["waveform"]
    if waveform.shape[1] == 1:
        return audio
    mono = waveform.mean(dim=1, keepdim=True)
    return {"waveform": mono, "sample_rate": audio["sample_rate"]}


def write_audio_file(audio: dict, output_path: Path, *, format_name: str = "flac") -> Path:
    """Write an AUDIO dict to disk using PyAV."""
    fmt = (format_name or "flac").lower().lstrip(".")
    if fmt not in {"flac", "mp3", "wav"}:
        raise ValueError(f"Unsupported audio format: {format_name!r}")
    waveform = audio["waveform"].detach().cpu()
    sample_rate = int(audio["sample_rate"])
    if waveform.shape[-1] <= 0:
        raise ValueError("Refusing to write empty audio.")
    if waveform.shape[0] != 1:
        logger.warning("write_audio_file: saving batch item 0 of %s", waveform.shape[0])
    clip = waveform[0]
    layout = "mono" if clip.shape[0] == 1 else "stereo"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    buffer = BytesIO()
    container = av.open(buffer, mode="w", format="wav" if fmt == "wav" else fmt)
    if fmt == "mp3":
        stream = container.add_stream("libmp3lame", rate=sample_rate, layout=layout)
        stream.bit_rate = 192000
    elif fmt == "wav":
        stream = container.add_stream("pcm_s16le", rate=sample_rate, layout=layout)
    else:
        stream = container.add_stream("flac", rate=sample_rate, layout=layout)
    array = clip.movedim(0, 1).reshape(1, -1).float().numpy()
    if fmt == "wav":
        array = (array.clip(-1.0, 1.0) * 32767.0).astype("int16")
        frame = av.AudioFrame.from_ndarray(array, format="s16", layout=layout)
    else:
        frame = av.AudioFrame.from_ndarray(array, format="flt", layout=layout)
    frame.sample_rate = sample_rate
    frame.pts = 0
    container.mux(stream.encode(frame))
    container.mux(stream.encode(None))
    container.close()
    buffer.seek(0)
    with output_path.open("wb") as handle:
        handle.write(buffer.getbuffer())
    return output_path.resolve()