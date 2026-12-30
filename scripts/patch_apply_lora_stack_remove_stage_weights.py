"""Remove character/clothing inputs from Apply LoRA Stack; insert Scale LoRA Stack Weights where wired."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = [
    ROOT / "workflows" / "image" / "generate" / "gen_illustrious_cards_polish_upscale_face_eye.json",
    ROOT / "workflows" / "image" / "generate" / "gen_illustrious_cards_upscale_face.json",
    ROOT / "workflows" / "image" / "generate" / "gen_krea_2_cards_face_upscale.json",
    ROOT / "workflows" / "image" / "examples" / "basic_example.json",
    ROOT / "workflows" / "image" / "examples" / "prompt_and_loras.json",
]
WEIGHT_NAMES = frozenset({"character_weight", "clothing_weight"})
UE = {"widget_ue_connectable": {}, "version": "8.0.1", "input_ue_unconnectable": {}}


def artsy_props(name: str) -> dict:
    return {
        "aux_id": "aiartsy77/ComfyUI-ArtsyStages",
        "ver": "0.49.3",
        "Node name for S&R": name,
        "cnr_id": "",
        "ue_properties": deepcopy(UE),
    }


def link_by_id(links: list, link_id: int | None) -> list | None:
    if link_id is None:
        return None
    for link in links:
        if link[0] == link_id:
            return link
    return None


def loras_input_index(apply_node: dict) -> int:
    for index, inp in enumerate(apply_node.get("inputs") or []):
        if inp.get("name") == "loras":
            return index
    raise ValueError("Apply LoRA Stack has no loras input")


def patch_workflow(data: dict) -> bool:
    changed = False
    links: list = data.setdefault("links", [])
    if any(n.get("type") == "ArtsyStages_ScaleLoraStackWeights" for n in data.get("nodes", [])):
        for node in data.get("nodes", []):
            if node.get("type") != "ArtsyStages_ApplyLoraStack":
                continue
            before = json.dumps(node.get("inputs"), sort_keys=True)
            _strip_weight_inputs(node)
            if json.dumps(node.get("inputs"), sort_keys=True) != before:
                changed = True
        return changed

    next_nid = max((int(n.get("id") or 0) for n in data.get("nodes", [])), default=0)
    next_lid = max((int(link[0]) for link in links), default=0)

    for apply_node in data.get("nodes", []):
        if apply_node.get("type") != "ArtsyStages_ApplyLoraStack":
            continue
        char_link_id = None
        cloth_link_id = None
        loras_link_id = None
        for inp in apply_node.get("inputs") or []:
            name = inp.get("name")
            if name == "character_weight":
                char_link_id = inp.get("link")
            elif name == "clothing_weight":
                cloth_link_id = inp.get("link")
            elif name == "loras":
                loras_link_id = inp.get("link")
        before = json.dumps(
            {
                "inputs": apply_node.get("inputs"),
                "widgets_values": apply_node.get("widgets_values"),
                "widgets_values_named": apply_node.get("widgets_values_named"),
            },
            sort_keys=True,
        )
        _strip_weight_inputs(apply_node)
        after = json.dumps(
            {
                "inputs": apply_node.get("inputs"),
                "widgets_values": apply_node.get("widgets_values"),
                "widgets_values_named": apply_node.get("widgets_values_named"),
            },
            sort_keys=True,
        )
        if before != after:
            changed = True
        if not (char_link_id or cloth_link_id):
            continue

        loras_slot = loras_input_index(apply_node)
        inbound = link_by_id(links, loras_link_id)
        if inbound is None:
            continue

        next_nid += 1
        scale_id = next_nid
        pos = apply_node.get("pos") or [0, 0]
        scale_node = {
            "id": scale_id,
            "type": "ArtsyStages_ScaleLoraStackWeights",
            "pos": [float(pos[0]) - 360, float(pos[1])],
            "size": [280, 106],
            "flags": {"collapsed": True},
            "order": int(apply_node.get("order") or 0) - 1,
            "mode": 0,
            "properties": artsy_props("ArtsyStages_ScaleLoraStackWeights"),
            "inputs": [
                {"name": "loras", "type": "LORA_STACK", "link": loras_link_id},
            ],
            "outputs": [{"name": "loras", "type": "LORA_STACK", "links": []}],
            "widgets_values": [-1, -1],
            "widgets_values_named": {"character_weight": -1, "clothing_weight": -1},
            "title": f"Scale weights ({apply_node.get('title') or 'LoRAs'})",
        }
        if char_link_id:
            scale_node["inputs"].append(
                {
                    "name": "character_weight",
                    "type": "FLOAT",
                    "link": char_link_id,
                }
            )
            weight_link = link_by_id(links, char_link_id)
            if weight_link:
                weight_link[3] = scale_id
                weight_link[4] = 1
        if cloth_link_id:
            scale_node["inputs"].append(
                {
                    "name": "clothing_weight",
                    "type": "FLOAT",
                    "link": cloth_link_id,
                }
            )
            weight_link = link_by_id(links, cloth_link_id)
            if weight_link:
                weight_link[3] = scale_id
                weight_link[4] = 2 if char_link_id else 1

        inbound[3] = scale_id
        inbound[4] = 0

        next_lid += 1
        out_link_id = next_lid
        links.append([out_link_id, scale_id, 0, apply_node["id"], loras_slot, "LORA_STACK"])
        scale_node["outputs"][0]["links"] = [out_link_id]
        for inp in apply_node["inputs"]:
            if inp.get("name") == "loras":
                inp["link"] = out_link_id

        data["nodes"].append(scale_node)
        changed = True

    if changed:
        data["last_node_id"] = max((int(n.get("id") or 0) for n in data.get("nodes", [])), default=0)
        data["last_link_id"] = max((int(link[0]) for link in links), default=0)
    return changed


def _strip_weight_inputs(apply_node: dict) -> None:
    apply_node["inputs"] = [
        inp for inp in (apply_node.get("inputs") or []) if inp.get("name") not in WEIGHT_NAMES
    ]
    named = apply_node.get("widgets_values_named")
    if isinstance(named, dict):
        for key in WEIGHT_NAMES:
            named.pop(key, None)
    widgets = apply_node.get("widgets_values")
    if isinstance(widgets, list) and len(widgets) > 2:
        apply_node["widgets_values"] = widgets[:2]


def main() -> None:
    for path in WORKFLOWS:
        if not path.is_file():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        if not patch_workflow(data):
            print(f"{path.name}: already patched")
            continue
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        print(f"Patched {path.name}")


if __name__ == "__main__":
    main()