"""Wire backend-specific upscale prompt resolving in gen_illustrious_cards_polish_upscale_face_eye.json."""

from __future__ import annotations

import json
import sys
from pathlib import Path

DEFAULT_WORKFLOW = Path(__file__).resolve().parents[1] / "workflows" / "image" / "generate" / "gen_illustrious_cards_polish_upscale_face_eye.json"
CONTROL_NODE = 282
SCENE_GET = 204
CHARACTER_GET = 205
IMAGE_BASE_PROMPT_GET = 442
UPSCALE_PARTS_NODE = 68
RESOLVER_NODE = 460
UPSCALE_CONTROL_OUTPUT_BACKEND = 2


def node_by_id(nodes: list[dict], node_id: int) -> dict:
    return next(node for node in nodes if node["id"] == node_id)


def input_slot(node: dict, name: str) -> int:
    for index, inp in enumerate(node.get("inputs") or []):
        if inp.get("name") == name:
            return index
    raise KeyError(f"Node {node['id']} has no input {name}")


def add_link(data: dict, src: int, src_slot: int, dst: int, dst_slot: int, typ: str) -> int:
    data["last_link_id"] = int(data["last_link_id"]) + 1
    lid = data["last_link_id"]
    data["links"].append([lid, src, src_slot, dst, dst_slot, typ])
    src_node = node_by_id(data["nodes"], src)
    out = src_node["outputs"][src_slot]
    out.setdefault("links", [])
    if out["links"] is None:
        out["links"] = []
    if lid not in out["links"]:
        out["links"].append(lid)
    dst_node = node_by_id(data["nodes"], dst)
    dst_node["inputs"][dst_slot]["link"] = lid
    return lid


def drop_link(data: dict, link_id: int) -> None:
    data["links"] = [link for link in data["links"] if link[0] != link_id]
    for node in data["nodes"]:
        for output in node.get("outputs") or []:
            if output.get("links"):
                output["links"] = [lid for lid in output["links"] if lid != link_id]
        for inp in node.get("inputs") or []:
            if inp.get("link") == link_id:
                inp["link"] = None


def patch_workflow(path: Path) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    resolver = node_by_id(data["nodes"], RESOLVER_NODE)
    if resolver.get("type") != "ArtsyStages_ResolveBackendUpscalePrompt":
        raise SystemExit(f"Node {RESOLVER_NODE} is not ResolveBackendUpscalePrompt in {path}")

    desired_inputs = [
        {"name": "backend", "type": "STRING", "link": None},
        {"name": "card", "type": "BASE_PROMPT_CARD", "link": None},
        {"name": "scene", "shape": 7, "type": "SCENE", "link": None},
        {"name": "character_card", "shape": 7, "type": "CHARACTER_CARD", "link": None},
        {"name": "parts", "shape": 7, "type": "PROMPT_PARTS", "link": None},
        {"name": "extra", "shape": 7, "type": "STRING", "link": None},
    ]
    preserved: dict[str, int | None] = {
        inp["name"]: inp.get("link") for inp in resolver.get("inputs") or [] if inp.get("name")
    }
    for spec in desired_inputs:
        link = preserved.get(spec["name"])
        if link is not None:
            spec["link"] = link
    resolver["inputs"] = desired_inputs
    resolver["size"] = [max(resolver.get("size", [320, 166])[0], 320), max(resolver.get("size", [320, 166])[1], 180)]

    backend_idx = input_slot(resolver, "backend")
    for inp in resolver.get("inputs") or []:
        if inp.get("name") in {"substrate_card", "style_selection", "style_prompt_card"}:
            inp["link"] = None

    card_inp = next(inp for inp in resolver["inputs"] if inp["name"] == "card")
    if card_inp.get("link") == 628:
        drop_link(data, 628)
        card_inp["link"] = None

    if resolver["inputs"][backend_idx].get("link") is None:
        add_link(
            data,
            CONTROL_NODE,
            UPSCALE_CONTROL_OUTPUT_BACKEND,
            RESOLVER_NODE,
            backend_idx,
            "STRING",
        )

    card_idx = input_slot(resolver, "card")
    if resolver["inputs"][card_idx].get("link") is None:
        add_link(data, IMAGE_BASE_PROMPT_GET, 0, RESOLVER_NODE, card_idx, "BASE_PROMPT_CARD")

    scene_idx = input_slot(resolver, "scene")
    if resolver["inputs"][scene_idx].get("link") is None:
        add_link(data, SCENE_GET, 0, RESOLVER_NODE, scene_idx, "SCENE")

    character_idx = input_slot(resolver, "character_card")
    if resolver["inputs"][character_idx].get("link") is None:
        add_link(data, CHARACTER_GET, 0, RESOLVER_NODE, character_idx, "CHARACTER_CARD")

    parts_idx = input_slot(resolver, "parts")
    if resolver["inputs"][parts_idx].get("link") is None:
        add_link(data, UPSCALE_PARTS_NODE, 0, RESOLVER_NODE, parts_idx, "PROMPT_PARTS")

    if len(resolver.get("outputs") or []) < 3:
        resolver["outputs"].append(
            {"name": "template_id", "type": "STRING", "slot_index": 2, "links": []}
        )

    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"Updated {path} last_link_id={data['last_link_id']}")


def main() -> None:
    paths = [Path(arg) for arg in sys.argv[1:]] or [DEFAULT_WORKFLOW]
    for path in paths:
        if path.is_file():
            patch_workflow(path)


if __name__ == "__main__":
    main()