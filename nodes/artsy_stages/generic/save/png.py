"""PNG output and scene metadata for Save Image."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .util import as_text


def scene_metadata(scene: dict[str, Any] | None) -> dict[str, str]:
    """Extract pose, perspective, and expression metadata from a resolved scene."""
    if not isinstance(scene, dict):
        return {}
    prompts = scene.get("prompts") if isinstance(scene.get("prompts"), dict) else {}
    return {
        "pose": as_text(scene.get("pose_id") or scene.get("requested_pose_id")),
        "perspective": as_text(scene.get("perspective_id") or scene.get("requested_perspective_id")),
        "expression": as_text(scene.get("expression_id") or scene.get("requested_expression_id")),
        "combo": as_text(scene.get("resolved_combo") or scene.get("combo")),
        "pose_prompt": as_text(prompts.get("pose")),
        "perspective_prompt": as_text(prompts.get("perspective")),
        "expression_prompt": as_text(prompts.get("expression")),
    }


def write_png(image: Any, path: Path, metadata: dict[str, Any]) -> None:
    """Write one IMAGE tensor frame to a PNG with text metadata."""
    import numpy as np
    from PIL import Image, PngImagePlugin

    array = image.detach().cpu().numpy() if hasattr(image, "detach") else image
    pixels = np.clip(255.0 * array, 0, 255).astype(np.uint8)
    frame = Image.fromarray(pixels)
    info = PngImagePlugin.PngInfo()
    for key, value in metadata.items():
        if value in (None, ""):
            continue
        text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        info.add_text(str(key), text)
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.save(path, pnginfo=info)