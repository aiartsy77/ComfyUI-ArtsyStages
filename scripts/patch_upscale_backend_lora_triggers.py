"""Append per-group UpscaleBackendLoras extra text to backend positive prompts."""

from __future__ import annotations

import json
import sys
from pathlib import Path

DEFAULT_WORKFLOW = Path(__file__).resolve().parents[1] / "workflows" / "image" / "generate" / "gen_illustrious_cards_polish_upscale_face_eye.json"

# lora node id -> (Get_upscale_prompt id, encoder id, encoder input name)
GROUP_WIRING = [
    (521, 435, 352, "text"),
    (523, 436, 359, "text"),
    (524, 437, 366, "text"),
    (525, 438, 373, "text"),
    (526, 440, 387, "text"),
    (527, 441, 397, "prompt"),
    (528, 472, 463, "text"),
    (529, 486, 477, "text"),
    (530, 500, 491, "text"),
]


def node_by_id(nodes: list[dict], node_id: int) -> dict:
    return next(node for node in nodes if node["id"] == node_id)


def input_slot(node: dict, name: str) -> int:
    for index, inp in enumerate(node.get("inputs") or []):
        if inp.get("name") == name:
            return index
    raise KeyError(f"Node {node.get('id')} has no input {name!r}")


def drop_link(data: dict, link_id: int) -> None:
    data["links"] = [link for link in data["links"] if link[0] != link_id]
    for node in data["nodes"]:
        for output in node.get("outputs") or []:
            if output.get("links"):
                output["links"] = [lid for lid in output["links"] if lid != link_id]
        for inp in node.get("inputs") or []:
            if inp.get("link") == link_id:
                inp["link"] = None


def add_link(data: dict, src: int, src_slot: int, dst: int, dst_slot: int, typ: str) -> int:
    data["last_link_id"] = int(data["last_link_id"]) + 1
    lid = int(data["last_link_id"])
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


def ensure_lora_node_sockets(node: dict) -> None:
    inputs = node.setdefault("inputs", [])
    if not any(inp.get("name") == "prompt" for inp in inputs):
        inputs.append(
            {
                "name": "prompt",
                "type": "STRING",
                "shape": 7,
                "link": None,
            }
        )
    outputs = node.setdefault("outputs", [])
    by_name = {out.get("name"): out for out in outputs}
    loras = by_name.get("loras") or {"name": "loras", "type": "LORA_STACK", "links": []}
    extra = by_name.get("extra") or {"name": "extra", "type": "STRING", "links": []}
    prompt = by_name.get("prompt") or {"name": "prompt", "type": "STRING", "links": []}
    summary = by_name.get("summary") or {"name": "summary", "type": "STRING", "links": []}
    node["outputs"] = [
        {**loras, "name": "loras", "type": "LORA_STACK", "slot_index": 0, "links": loras.get("links") or []},
        {**extra, "name": "extra", "type": "STRING", "slot_index": 1, "links": extra.get("links") or []},
        {**prompt, "name": "prompt", "type": "STRING", "slot_index": 2, "links": prompt.get("links") or []},
        {**summary, "name": "summary", "type": "STRING", "slot_index": 3, "links": summary.get("links") or []},
    ]


def patch_workflow(path: Path) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    nodes = data["nodes"]

    for node in nodes:
        if node.get("type") == "ArtsyStages_UpscaleBackendLoras":
            ensure_lora_node_sockets(node)

    for lora_id, get_id, encoder_id, encoder_input in GROUP_WIRING:
        lora = node_by_id(nodes, lora_id)
        get_node = node_by_id(nodes, get_id)
        encoder = node_by_id(nodes, encoder_id)
        if lora.get("type") != "ArtsyStages_UpscaleBackendLoras":
            raise SystemExit(f"Node {lora_id} is not UpscaleBackendLoras")

        prompt_slot = input_slot(lora, "prompt")
        encoder_slot = input_slot(encoder, encoder_input)
        existing_prompt_link = lora["inputs"][prompt_slot].get("link")
        existing_encoder_link = encoder["inputs"][encoder_slot].get("link")

        if existing_prompt_link is not None and existing_encoder_link is not None:
            prompt_out_links = lora["outputs"][2].get("links") or []
            if existing_encoder_link in prompt_out_links:
                print(f"Skip {lora.get('title')}: already wired")
                continue

        if existing_encoder_link is not None:
            drop_link(data, existing_encoder_link)
        if existing_prompt_link is not None:
            drop_link(data, existing_prompt_link)

        add_link(data, get_id, 0, lora_id, prompt_slot, "STRING")
        add_link(data, lora_id, 2, encoder_id, encoder_slot, "STRING")
        print(f"Wired {lora.get('title')}: Get {get_id} -> LoRAs {lora_id} -> encoder {encoder_id}")

    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"Updated {path}")


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_WORKFLOW
    patch_workflow(path)


if __name__ == "__main__":
    main()
