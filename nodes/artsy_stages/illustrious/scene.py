"""Compose and resolve scene selections from pose, perspective, and expression cards."""

from __future__ import annotations

import random
from typing import Any

from ..generic.scene_cards import (
    find_scene_card_by_id,
    resolve_openpose_file,
    scene_cards_mtime_token,
)


def _as_text(value: Any) -> str:
    """Coerce a value to a stripped string."""
    if value is None:
        return ""
    return str(value).strip()


def format_combo(pose: str, perspective: str, expression: str, extra: str = "") -> str:
    """Build the metadata combo string from requested ids."""
    combo = f"{_as_text(pose)};{_as_text(perspective)};{_as_text(expression)}"
    extra_text = _as_text(extra)
    if extra_text:
        combo = f"{combo};{extra_text}"
    return combo


def parse_combo(combo: str) -> dict[str, str]:
    """Parse a combo string into requested ids and extra prompt text."""
    parts = [part.strip() for part in (combo or "").split(";")]
    pose = parts[0] if len(parts) > 0 else ""
    perspective = parts[1] if len(parts) > 1 else ""
    expression = parts[2] if len(parts) > 2 else ""
    extra = ";".join(parts[3:]).strip() if len(parts) > 3 else ""
    return {
        "pose": pose,
        "perspective": perspective,
        "expression": expression,
        "extra": extra,
    }


def make_selection(
    pose: str,
    perspective: str,
    expression: str,
    extra: str = "",
) -> dict[str, str]:
    """Return a structured scene selection."""
    selection = {
        "pose": _as_text(pose),
        "perspective": _as_text(perspective),
        "expression": _as_text(expression),
        "extra": _as_text(extra),
    }
    selection["combo"] = format_combo(
        selection["pose"],
        selection["perspective"],
        selection["expression"],
        selection["extra"],
    )
    return selection


def selection_from_inputs(
    selection: dict[str, Any] | None,
    combo: str = "",
) -> dict[str, str]:
    """Prefer a structured selection; otherwise parse a combo string."""
    if isinstance(selection, dict) and any(_as_text(selection.get(key)) for key in ("pose", "perspective", "expression")):
        return make_selection(
            _as_text(selection.get("pose")),
            _as_text(selection.get("perspective")),
            _as_text(selection.get("expression")),
            _as_text(selection.get("extra")),
        )
    parsed = parse_combo(combo)
    if not any(parsed[key] for key in ("pose", "perspective", "expression")):
        raise ValueError("Connect a scene selection or provide a combo string.")
    return make_selection(parsed["pose"], parsed["perspective"], parsed["expression"], parsed["extra"])


def _resolve_group_or_card(card_type: str, requested_id: str, rng: random.Random) -> tuple[dict[str, Any], str]:
    """Load a card, expanding a group to one member with the given RNG."""
    requested = find_scene_card_by_id(card_type, requested_id)
    if requested.get("kind") != "group":
        return requested, requested_id
    members = [member for member in requested.get("members") or [] if _as_text(member)]
    if not members:
        raise ValueError(f"{card_type.capitalize()} group '{requested_id}' has no members.")
    chosen_id = rng.choice(members)
    chosen = find_scene_card_by_id(card_type, chosen_id)
    if chosen.get("kind") == "group":
        raise ValueError(f"Nested groups are not allowed: {chosen_id}")
    return chosen, chosen_id


def _join_prompt(*parts: str) -> str:
    """Join non-empty prompt fragments with comma separation."""
    cleaned = [part.strip().strip(",") for part in parts if part and part.strip()]
    return ", ".join(cleaned)


def _merge_tags(*groups: list[str]) -> list[str]:
    """Merge tag lists while preserving order."""
    merged: list[str] = []
    seen: set[str] = set()
    for group in groups:
        for tag in group or []:
            text = _as_text(tag)
            if not text or text in seen:
                continue
            seen.add(text)
            merged.append(text)
    return merged


def resolve_scene_selection(selection: dict[str, str], seed: int) -> dict[str, Any]:
    """Resolve cards, expand groups, and build the SCENE dictionary."""
    rng = random.Random(int(seed))
    pose_card, pose_id = _resolve_group_or_card("pose", selection["pose"], rng)
    perspective_card, perspective_id = _resolve_group_or_card("perspective", selection["perspective"], rng)
    expression_card, expression_id = _resolve_group_or_card("expression", selection["expression"], rng)

    override = bool(pose_card.get("override_perspective"))
    pose_prompt = _as_text(pose_card.get("prompt"))
    trigger = _as_text(pose_card.get("trigger"))
    if trigger:
        pose_prompt = _join_prompt(trigger, pose_prompt)
    perspective_prompt = "" if override else _as_text(perspective_card.get("prompt"))
    expression_prompt = _as_text(expression_card.get("prompt"))
    extra = _as_text(selection.get("extra"))

    if override:
        visible = dict(pose_card.get("visible") or {})
        framing = dict(pose_card.get("framing") or {})
        pose_zoom = int(pose_card.get("zoom") or 0)
        zoom = pose_zoom if pose_zoom > 0 else int(perspective_card.get("zoom") or 0)
    else:
        visible = dict(perspective_card.get("visible") or {})
        framing = dict(perspective_card.get("framing") or {})
        pose_zoom = int(pose_card.get("zoom") or 0)
        perspective_zoom = int(perspective_card.get("zoom") or 0)
        zoom = pose_zoom if pose_zoom > 0 else perspective_zoom

    openpose_rel = _as_text(pose_card.get("openpose"))
    openpose_path = ""
    if openpose_rel:
        resolved = resolve_openpose_file(openpose_rel)
        openpose_path = str(resolved).replace("\\", "/") if resolved is not None else openpose_rel.replace("\\", "/")

    scene_prompt = _join_prompt(pose_prompt, perspective_prompt, expression_prompt, extra)
    requested_combo = selection.get("combo") or format_combo(
        selection["pose"],
        selection["perspective"],
        selection["expression"],
        extra,
    )
    resolved_combo = format_combo(pose_id, perspective_id, expression_id, extra)
    return {
        "combo": requested_combo,
        "resolved_combo": resolved_combo,
        "seed": int(seed),
        "requested_pose_id": selection["pose"],
        "requested_perspective_id": selection["perspective"],
        "requested_expression_id": selection["expression"],
        "pose_id": pose_id,
        "perspective_id": perspective_id,
        "expression_id": expression_id,
        "override_perspective": override,
        "prompts": {
            "pose": pose_prompt,
            "perspective": perspective_prompt,
            "expression": expression_prompt,
            "extra": extra,
            "scene": scene_prompt,
        },
        "lora": _as_text(pose_card.get("lora")),
        "openpose_path": openpose_path,
        "zoom": zoom,
        "visible": {
            "front": bool(visible.get("front")),
            "rear": bool(visible.get("rear")),
        },
        "framing": {
            "face": bool(framing.get("face")),
            "torso": bool(framing.get("torso")),
            "hips": bool(framing.get("hips")),
            "thighs": bool(framing.get("thighs")),
            "legs": bool(framing.get("legs")),
            "full_body": bool(framing.get("full_body")),
        },
        "tags": _merge_tags(
            list(pose_card.get("tags") or []),
            [] if override else list(perspective_card.get("tags") or []),
            list(expression_card.get("tags") or []),
        ),
        "cards": {
            "pose": {key: value for key, value in pose_card.items() if key != "_path"},
            "perspective": {key: value for key, value in perspective_card.items() if key != "_path"},
            "expression": {key: value for key, value in expression_card.items() if key != "_path"},
        },
    }


class ComposeScene:
    """Pick pose, perspective, and expression cards into a structured selection."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "pose": ("STRING", {"default": "", "multiline": False}),
                "perspective": ("STRING", {"default": "", "multiline": False}),
                "expression": ("STRING", {"default": "", "multiline": False}),
                "extra": ("STRING", {"default": "", "multiline": False}),
            },
        }

    RETURN_TYPES = ("SCENE_SELECTION", "STRING")
    RETURN_NAMES = ("selection", "combo")
    FUNCTION = "compose"
    CATEGORY = "ArtsyStages/Scene"

    def compose(self, pose: str, perspective: str, expression: str, extra: str = "") -> tuple[dict[str, str], str]:
        selection = make_selection(pose, perspective, expression, extra)
        if not selection["pose"] or not selection["perspective"] or not selection["expression"]:
            raise ValueError("Select a pose, perspective, and expression.")
        return (selection, selection["combo"])


class ResolveScene:
    """Resolve a scene selection or combo string into prompts and visibility facts."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "seed": ("INT", {"default": 0, "min": 0, "max": 0xFFFFFFFFFFFFFFFF}),
            },
            "optional": {
                "selection": ("SCENE_SELECTION",),
                "combo": ("STRING", {"default": "", "multiline": False}),
            },
        }

    RETURN_TYPES = (
        "SCENE",
        "STRING",
        "STRING",
        "STRING",
        "STRING",
        "STRING",
        "STRING",
        "STRING",
        "INT",
    )
    RETURN_NAMES = (
        "scene",
        "scene_prompt",
        "pose",
        "perspective",
        "expression",
        "lora",
        "openpose_path",
        "combo",
        "zoom",
    )
    FUNCTION = "resolve"
    CATEGORY = "ArtsyStages/Scene"

    def resolve(
        self,
        seed: int,
        selection: dict[str, Any] | None = None,
        combo: str = "",
    ) -> tuple[Any, ...]:
        requested = selection_from_inputs(selection, combo)
        scene = resolve_scene_selection(requested, seed)
        prompts = scene["prompts"]
        return (
            scene,
            prompts["scene"],
            prompts["pose"],
            prompts["perspective"],
            prompts["expression"],
            scene["lora"],
            scene["openpose_path"],
            scene["combo"],
            int(scene["zoom"]),
        )

    @classmethod
    def IS_CHANGED(
        cls,
        seed: int,
        selection: dict[str, Any] | None = None,
        combo: str = "",
    ) -> str:
        requested = ""
        try:
            requested = str(selection_from_inputs(selection, combo))
        except ValueError:
            requested = f"{selection}|{combo}"
        return f"{seed}|{requested}|{scene_cards_mtime_token()}"


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_ComposeScene": ComposeScene,
    "ArtsyStages_ResolveScene": ResolveScene,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_ComposeScene": "Compose Scene",
    "ArtsyStages_ResolveScene": "Resolve Scene",
}
