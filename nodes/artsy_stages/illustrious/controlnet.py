"""Apply OpenPose ControlNet to the first sampler when a pose image is selected."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..generic.scene_cards import resolve_openpose_file

PREFERRED_CONTROLNETS = (
    "SDXL\\IllustriousXL_openpose.safetensors",
    "SDXL/IllustriousXL_openpose.safetensors",
)


def _as_text(value: Any) -> str:
    """Coerce a value to a stripped string."""
    if value is None:
        return ""
    return str(value).strip()


def controlnet_choices() -> list[str]:
    """Return installed ControlNet filenames for COMBO widgets."""
    try:
        import folder_paths

        names = folder_paths.get_filename_list("controlnet")
        if names:
            return names
    except Exception:
        pass
    return [PREFERRED_CONTROLNETS[0]]


def default_openpose_controlnet(names: list[str] | None = None) -> str:
    """Pick the Illustrious OpenPose ControlNet when it is installed."""
    choices = names if names is not None else controlnet_choices()
    for preferred in PREFERRED_CONTROLNETS:
        if preferred in choices:
            return preferred
    for name in choices:
        lowered = name.lower().replace("\\", "/")
        if "openpose" in lowered and "illustrious" in lowered:
            return name
    for name in choices:
        if "openpose" in name.lower():
            return name
    return choices[0] if choices else ""


def resolve_openpose_image(openpose_path: str) -> Path | None:
    """Return an existing OpenPose image path, or None when no pose is selected."""
    raw = _as_text(openpose_path).replace("\\", "/")
    if not raw:
        return None
    candidate = Path(raw)
    if candidate.is_file():
        return candidate
    resolved = resolve_openpose_file(raw)
    if resolved is not None and resolved.is_file():
        return resolved
    raise FileNotFoundError(f"OpenPose image not found: {raw}")


def latent_pixel_size(latent: dict[str, Any]) -> tuple[int, int]:
    """Return width and height in pixels for an SD latent."""
    samples = latent["samples"]
    height = int(samples.shape[-2]) * 8
    width = int(samples.shape[-1]) * 8
    return width, height


def _blank_image() -> Any:
    """Return a tiny black image used when ControlNet is inactive."""
    import torch

    return torch.zeros((1, 64, 64, 3), dtype=torch.float32)


def load_openpose_image(path: Path, width: int, height: int) -> Any:
    """Load an OpenPose image and resize it to the sampler resolution."""
    import numpy as np
    import torch
    from PIL import Image, ImageOps

    with Image.open(path) as image:
        image = ImageOps.exif_transpose(image).convert("RGB")
        array = np.asarray(image).astype(np.float32) / 255.0
    tensor = torch.from_numpy(array)[None, ...]
    if tensor.shape[2] == width and tensor.shape[1] == height:
        return tensor
    import comfy.utils

    samples = tensor.movedim(-1, 1)
    samples = comfy.utils.common_upscale(samples, width, height, "nearest-exact", "center")
    return samples.movedim(1, -1)


class ApplyOpenPoseControlNet:
    """Load an OpenPose image and apply ControlNet only when a pose path is present."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        choices = controlnet_choices()
        return {
            "required": {
                "positive": ("CONDITIONING",),
                "negative": ("CONDITIONING",),
                "latent": ("LATENT",),
                "openpose_path": ("STRING", {"forceInput": True}),
                "controlnet_name": (choices, {"default": default_openpose_controlnet(choices)}),
                "strength": ("FLOAT", {"default": 0.8, "min": 0.0, "max": 10.0, "step": 0.01}),
                "start_percent": ("FLOAT", {"default": 0.0, "min": 0.0, "max": 1.0, "step": 0.001}),
                "end_percent": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 1.0, "step": 0.001}),
            },
            "optional": {
                "vae": ("VAE",),
            },
        }

    RETURN_TYPES = ("CONDITIONING", "CONDITIONING", "IMAGE")
    RETURN_NAMES = ("positive", "negative", "pose_image")
    FUNCTION = "apply"
    CATEGORY = "ArtsyStages/Stages"

    def apply(
        self,
        positive: Any,
        negative: Any,
        latent: dict[str, Any],
        openpose_path: str,
        controlnet_name: str,
        strength: float = 0.8,
        start_percent: float = 0.0,
        end_percent: float = 1.0,
        vae: Any = None,
    ) -> tuple[Any, Any, Any]:
        image_path = resolve_openpose_image(openpose_path)
        if image_path is None or float(strength) == 0.0:
            return (positive, negative, _blank_image())
        width, height = latent_pixel_size(latent)
        pose_image = load_openpose_image(image_path, width, height)
        from nodes import ControlNetApplyAdvanced, ControlNetLoader

        control_net = ControlNetLoader().load_controlnet(controlnet_name)[0]
        conditioned = ControlNetApplyAdvanced().apply_controlnet(
            positive,
            negative,
            control_net,
            pose_image,
            float(strength),
            float(start_percent),
            float(end_percent),
            vae=vae,
        )
        return (conditioned[0], conditioned[1], pose_image)

    @classmethod
    def IS_CHANGED(
        cls,
        positive: Any = None,
        negative: Any = None,
        latent: Any = None,
        openpose_path: str = "",
        controlnet_name: str = "",
        strength: float = 0.8,
        start_percent: float = 0.0,
        end_percent: float = 1.0,
        vae: Any = None,
    ) -> str:
        path_text = _as_text(openpose_path)
        mtime = 0.0
        try:
            image_path = resolve_openpose_image(path_text)
            if image_path is not None:
                mtime = image_path.stat().st_mtime
        except (OSError, ValueError):
            mtime = 0.0
        return f"{path_text}|{mtime}|{controlnet_name}|{strength}|{start_percent}|{end_percent}"

    @classmethod
    def VALIDATE_INPUTS(cls, openpose_path: str = "", controlnet_name: str = "") -> bool | str:
        try:
            resolve_openpose_image(openpose_path)
        except (OSError, ValueError) as exc:
            return str(exc)
        return True


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_ApplyOpenPoseControlNet": ApplyOpenPoseControlNet,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_ApplyOpenPoseControlNet": "Apply OpenPose ControlNet",
}
