"""Preview an image, optionally pause for approval, and pass it downstream."""

from __future__ import annotations

import asyncio
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

_SAFE_NODE_ID = re.compile(r"[^A-Za-z0-9._-]+")
_HELD_PREFIX = "artsy_review_held_"
_PREVIEW_PREFIX = "artsy_review_"
FROM_INPUT = "(from input)"


@dataclass
class PauseState:
    """In-memory wait state for one Review Image node."""

    event: asyncio.Event
    loop: asyncio.AbstractEventLoop
    image: Any
    preview: dict[str, str]
    replacement: str = ""


@dataclass
class ReviewStore:
    """Process-wide pause and preview state keyed by node id."""

    pauses: dict[str, PauseState] = field(default_factory=dict)
    held_images: dict[str, Any] = field(default_factory=dict)
    previews: dict[str, dict[str, Any]] = field(default_factory=dict)


STORE = ReviewStore()


def _as_text(value: Any) -> str:
    """Coerce a value to a stripped string."""
    if value is None:
        return ""
    return str(value).strip()


def _loaded_image_name(value: Any) -> str:
    """Return a selected file name, or empty when the node should use its input."""
    name = _as_text(value)
    if not name or name == FROM_INPUT:
        return ""
    return name


def _node_key(node_id: Any) -> str:
    """Normalize a ComfyUI node id for maps and filenames."""
    return _as_text(node_id) or "node"


def _safe_node_token(node_id: Any) -> str:
    """Return a filesystem-safe token for a node id."""
    return _SAFE_NODE_ID.sub("_", _node_key(node_id)) or "node"


def list_input_images() -> list[str]:
    """Return image filenames from the ComfyUI input directory."""
    try:
        import folder_paths
    except ImportError:
        return [FROM_INPUT]

    input_dir = folder_paths.get_input_directory()
    try:
        names = [
            name
            for name in os.listdir(input_dir)
            if os.path.isfile(os.path.join(input_dir, name))
        ]
        names = folder_paths.filter_files_content_types(names, ["image"])
    except OSError:
        names = []
        names = sorted(set(names), key=str.lower)
    return [FROM_INPUT, *names]


def load_image_tensor(name: str) -> Any:
    """Load an input image file as a ComfyUI IMAGE tensor."""
    import folder_paths
    import numpy as np
    import torch
    from PIL import Image, ImageOps

    image_name = _loaded_image_name(name)
    if not image_name:
        raise ValueError("No image file selected.")
    if not folder_paths.exists_annotated_filepath(image_name):
        raise ValueError(f"Invalid image file: {image_name}")

    image_path = folder_paths.get_annotated_filepath(image_name)
    with Image.open(image_path) as raw:
        image = ImageOps.exif_transpose(raw).convert("RGB")
        array = np.array(image).astype(np.float32) / 255.0
    return torch.from_numpy(array)[None, ...]


def _first_image_array(image: Any) -> Any:
    """Return the first image in a batch as a uint8 numpy array."""
    import numpy as np

    tensor = image[0] if getattr(image, "shape", None) is not None and len(image.shape) == 4 else image
    array = tensor.detach().cpu().numpy() if hasattr(tensor, "detach") else np.asarray(tensor)
    return np.clip(array * 255.0, 0, 255).astype(np.uint8)


def _save_png(image: Any, path: Path) -> None:
    """Write one IMAGE tensor to a PNG file."""
    from PIL import Image

    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(_first_image_array(image)).save(path, compress_level=1)


def _temp_directory() -> Path:
    """Return the ComfyUI temp directory."""
    import folder_paths

    return Path(folder_paths.get_temp_directory())


def held_image_path(node_id: Any) -> Path:
    """Return the temp path used to keep the last reviewed image for a node."""
    return _temp_directory() / f"{_HELD_PREFIX}{_safe_node_token(node_id)}.png"


def save_review_preview(image: Any, node_id: Any) -> dict[str, str]:
    """Save a preview PNG and a held copy of the reviewed image."""
    token = _safe_node_token(node_id)
    preview_name = f"{_PREVIEW_PREFIX}{token}.png"
    preview_path = _temp_directory() / preview_name
    _save_png(image, preview_path)
    _save_png(image, held_image_path(node_id))
    preview = {"filename": preview_name, "subfolder": "", "type": "temp"}
    STORE.held_images[_node_key(node_id)] = image
    STORE.previews[_node_key(node_id)] = {
        "images": [preview],
        "waiting": False,
        "paused": False,
    }
    return preview


def load_held_image(node_id: Any) -> Any | None:
    """Return the last reviewed image for a node, if one is still available."""
    key = _node_key(node_id)
    held = STORE.held_images.get(key)
    if held is not None:
        return held
    path = held_image_path(node_id)
    if not path.is_file():
        return None
    import numpy as np
    import torch
    from PIL import Image, ImageOps

    with Image.open(path) as raw:
        image = ImageOps.exif_transpose(raw).convert("RGB")
        array = np.array(image).astype(np.float32) / 255.0
    tensor = torch.from_numpy(array)[None, ...]
    STORE.held_images[key] = tensor
    return tensor


def resolve_review_image(
    node_id: Any,
    image: Any = None,
    loaded_image: str = "",
    prefer_held: bool = False,
) -> Any:
    """Choose the image to preview: loaded file, held image, or wired input."""
    loaded_name = _loaded_image_name(loaded_image)
    if loaded_name:
        return load_image_tensor(loaded_name)
    if prefer_held:
        held = load_held_image(node_id)
        if held is not None:
            return held
    if image is not None:
        return image
    held = load_held_image(node_id)
    if held is not None:
        return held
    raise ValueError("Connect an image or load an image file into Review Image.")


def _notify_frontend(node_id: Any, preview: dict[str, str], waiting: bool, paused: bool) -> None:
    """Push preview state to the ComfyUI frontend."""
    payload = {
        "node_id": _node_key(node_id),
        "images": [preview],
        "waiting": waiting,
        "paused": paused,
    }
    STORE.previews[_node_key(node_id)] = payload
    try:
        from server import PromptServer
    except ImportError:
        return
    server = getattr(PromptServer, "instance", None)
    if server is None:
        return
    server.send_sync("artsy_stages.review", payload, getattr(server, "client_id", None))


def review_status(node_id: Any) -> dict[str, Any]:
    """Return the latest preview and wait state for one node."""
    key = _node_key(node_id)
    preview = dict(STORE.previews.get(key) or {})
    preview["node_id"] = key
    preview["waiting"] = key in STORE.pauses
    preview.setdefault("images", [])
    preview.setdefault("paused", False)
    return preview


def continue_review(node_id: Any, loaded_image: str = "") -> bool:
    """Approve the waiting image and let the paused workflow continue."""
    key = _node_key(node_id)
    state = STORE.pauses.get(key)
    if state is None:
        return False
    replacement = _loaded_image_name(loaded_image)
    if replacement:
        state.image = load_image_tensor(replacement)
        state.preview = save_review_preview(state.image, key)
        state.replacement = replacement
    state.loop.call_soon_threadsafe(state.event.set)
    return True


async def wait_for_approval(node_id: Any, image: Any, preview: dict[str, str]) -> Any:
    """Block this node until Continue is clicked or execution is interrupted."""
    import comfy.model_management

    key = _node_key(node_id)
    loop = asyncio.get_running_loop()
    state = PauseState(event=asyncio.Event(), loop=loop, image=image, preview=preview)
    STORE.pauses[key] = state
    _notify_frontend(key, preview, waiting=True, paused=True)
    try:
        while not state.event.is_set():
            comfy.model_management.throw_exception_if_processing_interrupted()
            await asyncio.sleep(0.05)
        return state.image
    finally:
        STORE.pauses.pop(key, None)
        current = STORE.previews.get(key) or {}
        current["waiting"] = False
        STORE.previews[key] = current
        _notify_frontend(key, state.preview, waiting=False, paused=True)


class ReviewImage:
    """Preview an image, optionally pause for approval, and pass it on."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "pause": ("BOOLEAN", {"default": True, "label_on": "pause", "label_off": "pass"}),
                "loaded_image": (list_input_images(), {"image_upload": True, "default": FROM_INPUT}),
                "skip_pause": ("BOOLEAN", {"default": False}),
            },
            "optional": {
                "image": ("IMAGE",),
            },
            "hidden": {
                "unique_id": "UNIQUE_ID",
            },
        }

    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("image",)
    FUNCTION = "review"
    OUTPUT_NODE = True
    CATEGORY = "ArtsyStages/Stages"
    DESCRIPTION = (
        "Preview an image, optionally pause for approval, and continue the workflow "
        "from this point. A file can be loaded to start later stages without re-running earlier ones."
    )

    async def review(
        self,
        pause: bool = True,
        loaded_image: str = "",
        skip_pause: bool = False,
        image: Any = None,
        unique_id: Any = None,
    ) -> dict[str, Any]:
        node_id = _node_key(unique_id)
        resolved = resolve_review_image(
            node_id,
            image=image,
            loaded_image=loaded_image,
            prefer_held=bool(skip_pause),
        )
        preview = save_review_preview(resolved, node_id)
        should_pause = bool(pause) and not bool(skip_pause)
        _notify_frontend(node_id, preview, waiting=should_pause, paused=bool(pause))
        if should_pause:
            resolved = await wait_for_approval(node_id, resolved, preview)
            preview = save_review_preview(resolved, node_id)
            _notify_frontend(node_id, preview, waiting=False, paused=True)
        return {"ui": {"images": [preview]}, "result": (resolved,)}

    @classmethod
    def IS_CHANGED(
        cls,
        pause: bool = True,
        loaded_image: str = "",
        skip_pause: bool = False,
        image: Any = None,
        unique_id: Any = None,
    ) -> float | str:
        if pause or skip_pause:
            return float("nan")
        loaded_name = _loaded_image_name(loaded_image)
        if not loaded_name:
            return ""
        try:
            import hashlib

            import folder_paths

            image_path = folder_paths.get_annotated_filepath(loaded_name)
            digest = hashlib.sha256()
            with open(image_path, "rb") as handle:
                digest.update(handle.read())
            return digest.hexdigest()
        except (OSError, ValueError):
            return loaded_name

    @classmethod
    def VALIDATE_INPUTS(cls, loaded_image: str = "", **_kwargs: Any) -> bool | str:
        loaded_name = _loaded_image_name(loaded_image)
        if not loaded_name:
            return True
        try:
            import folder_paths
        except ImportError:
            return True
        if not folder_paths.exists_annotated_filepath(loaded_name):
            return f"Invalid image file: {loaded_name}"
        return True


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_ReviewImage": ReviewImage,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_ReviewImage": "Review Image",
}
