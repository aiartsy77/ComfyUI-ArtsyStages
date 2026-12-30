"""Add Krea 2 save-mode tokens and Resolve Generic Save Path modes to the Krea 2 workflow."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[1] / "workflows" / "image" / "generate" / "gen_krea_2_cards_face_upscale.json"
UE = {"widget_ue_connectable": {}, "version": "8.0.1", "input_ue_unconnectable": {}}
CHARACTER_ID = 167
STYLE_PROMPT_ID = 117
STYLE_LORA_ID = 120
LAST_LABELS_ID = 89
SAVE_PATH_ID = 94
SAVE_IMAGE_ID = 68
SAVE_GROUP = "Resolve file name and metadata and save"
NEW_PROPERTIES = (
    ("character", "character"),
    ("character_lora", "character_lora"),
    ("style_lora", "style_lora"),
    ("style_prompt", "style_prompt"),
)


def artsy_props(name: str) -> dict:
    return {
        "aux_id": "aiartsy77/ComfyUI-ArtsyStages",
        "ver": "0.49.3",
        "Node name for S&R": name,
        "cnr_id": "",
        "ue_properties": deepcopy(UE),
    }


def get_props() -> dict:
    return {
        "Node name for S&R": "GetNode",
        "aux_id": "kijai/ComfyUI-KJNodes",
        "ue_properties": deepcopy(UE),
    }


def set_props(name: str) -> dict:
    return {
        "Node name for S&R": "SetNode",
        "aux_id": "kijai/ComfyUI-KJNodes",
        "previousName": name,
        "ue_properties": deepcopy(UE),
    }


def node_by_id(data: dict, node_id: int) -> dict:
    return next(node for node in data["nodes"] if node["id"] == node_id)


def add_link(data: dict, src: int, src_slot: int, dst: int, dst_slot: int, typ: str) -> int:
    data["last_link_id"] = int(data.get("last_link_id") or 0) + 1
    link_id = data["last_link_id"]
    data["links"].append([link_id, src, src_slot, dst, dst_slot, typ])
    src_node = node_by_id(data, src)
    out = src_node["outputs"][src_slot]
    links = out.get("links")
    if not isinstance(links, list):
        links = []
        out["links"] = links
    if link_id not in links:
        links.append(link_id)
    dst_node = node_by_id(data, dst)
    dst_node["inputs"][dst_slot]["link"] = link_id
    return link_id


def drop_link(data: dict, link_id: int) -> None:
    data["links"] = [link for link in data["links"] if link[0] != link_id]
    for node in data["nodes"]:
        for output in node.get("outputs") or []:
            links = output.get("links")
            if isinstance(links, list) and link_id in links:
                links.remove(link_id)
        for inp in node.get("inputs") or []:
            if inp.get("link") == link_id:
                inp["link"] = None


def ensure_output(node: dict, name: str, typ: str) -> int:
    outputs = node.setdefault("outputs", [])
    for index, output in enumerate(outputs):
        if output.get("name") == name:
            return index
    outputs.append({"name": name, "type": typ, "links": []})
    return len(outputs) - 1


def make_set(node_id: int, name: str, pos: list[float]) -> dict:
    return {
        "id": node_id,
        "type": "SetNode",
        "pos": pos,
        "size": [214, 60],
        "flags": {"collapsed": True},
        "order": 40,
        "mode": 0,
        "properties": set_props(name),
        "inputs": [{"name": "STRING", "type": "STRING", "link": None}],
        "outputs": [{"name": "*", "type": "*", "links": None}],
        "title": f"Set_{name}",
        "widgets_values": [name],
        "widgets_values_named": {"Constant": name},
    }


def make_get(node_id: int, name: str, pos: list[float]) -> dict:
    return {
        "id": node_id,
        "type": "GetNode",
        "pos": pos,
        "size": [214, 60],
        "flags": {"collapsed": True},
        "order": 40,
        "mode": 0,
        "properties": get_props(),
        "inputs": [],
        "outputs": [{"name": "STRING", "type": "STRING", "links": []}],
        "title": f"Get_{name}",
        "widgets_values": [name],
        "widgets_values_named": {"Constant": name},
    }


def make_add(node_id: int, key: str, pos: list[float]) -> dict:
    return {
        "id": node_id,
        "type": "ArtsyStages_AddSaveProperty",
        "pos": pos,
        "size": [300, 120],
        "flags": {"collapsed": True},
        "order": 110,
        "mode": 0,
        "properties": artsy_props("ArtsyStages_AddSaveProperty"),
        "inputs": [
            {"name": "labels", "shape": 7, "type": "SAVE_LABELS", "link": None},
            {"name": "text", "shape": 7, "type": "STRING", "link": None},
            {"name": "integer", "shape": 7, "type": "INT", "link": None},
            {"name": "number", "shape": 7, "type": "FLOAT", "link": None},
            {"name": "flag", "shape": 7, "type": "BOOLEAN", "link": None},
        ],
        "outputs": [{"name": "labels", "type": "SAVE_LABELS", "links": []}],
        "title": key,
        "widgets_values": [key, ""],
        "widgets_values_named": {"key": key, "value": ""},
    }


def update_save_path(node: dict) -> None:
    node["size"] = [320, 210]
    node["inputs"] = [{"name": "labels", "type": "SAVE_LABELS", "link": node["inputs"][0].get("link")}]
    node["widgets_values"] = ["krea2", "character", "{character}", "{tag}_{seed}", ""]
    node["widgets_values_named"] = {
        "profile": "krea2",
        "mode": "character",
        "path": "{character}",
        "filename": "{tag}_{seed}",
        "root": "",
    }


def main() -> None:
    data = json.loads(WORKFLOW.read_text(encoding="utf-8"))
    if any(node.get("title") == "character" and node.get("type") == "ArtsyStages_AddSaveProperty" for node in data["nodes"]):
        update_save_path(node_by_id(data, SAVE_PATH_ID))
        WORKFLOW.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("Krea workflow already has Krea 2 save-mode properties")
        return

    character = node_by_id(data, CHARACTER_ID)
    style_prompt = node_by_id(data, STYLE_PROMPT_ID)
    style_lora = node_by_id(data, STYLE_LORA_ID)
    last_labels = node_by_id(data, LAST_LABELS_ID)
    save_path = node_by_id(data, SAVE_PATH_ID)
    save_image = node_by_id(data, SAVE_IMAGE_ID)

    character_slot = ensure_output(character, "character", "STRING")
    character_lora_slot = ensure_output(character, "character_lora", "STRING")
    style_prompt_slot = ensure_output(style_prompt, "id", "STRING")
    style_lora_slot = ensure_output(style_lora, "style_lora", "STRING")

    old_path_links = [link[0] for link in data["links"] if link[3] == SAVE_PATH_ID and link[4] == 0]
    old_image_links = [
        link[0]
        for link in data["links"]
        if link[3] == SAVE_IMAGE_ID and link[4] == 2 and link[5] == "SAVE_LABELS"
    ]
    for link_id in old_path_links + old_image_links:
        drop_link(data, link_id)
    last_labels["outputs"][0]["links"] = []

    next_id = int(data.get("last_node_id") or 0)
    set_ids: dict[str, int] = {}
    set_specs = (
        ("character", CHARACTER_ID, character_slot, [2158.0, -2298.0]),
        ("character_lora", CHARACTER_ID, character_lora_slot, [2158.0, -2230.0]),
        ("style_prompt", STYLE_PROMPT_ID, style_prompt_slot, [2158.0, -680.0]),
        ("style_lora", STYLE_LORA_ID, style_lora_slot, [2158.0, -548.0]),
    )
    for name, src, slot, pos in set_specs:
        next_id += 1
        set_ids[name] = next_id
        data["nodes"].append(make_set(next_id, name, pos))
        add_link(data, src, slot, next_id, 0, "STRING")

    get_x = 963.0524472060181
    add_x = 1207.3730324950773
    get_y = 1492.0
    add_y = 1492.0
    prev_labels = LAST_LABELS_ID
    get_ids: dict[str, int] = {}
    for key, bus in NEW_PROPERTIES:
        next_id += 1
        get_ids[bus] = next_id
        data["nodes"].append(make_get(next_id, bus, [get_x, get_y]))
        get_y += 68
        next_id += 1
        add_id = next_id
        data["nodes"].append(make_add(add_id, key, [add_x, add_y]))
        add_link(data, prev_labels, 0, add_id, 0, "SAVE_LABELS")
        add_link(data, get_ids[bus], 0, add_id, 1, "STRING")
        prev_labels = add_id
        add_y += 78

    add_link(data, prev_labels, 0, SAVE_PATH_ID, 0, "SAVE_LABELS")
    add_link(data, prev_labels, 0, SAVE_IMAGE_ID, 2, "SAVE_LABELS")
    update_save_path(save_path)

    show_text = next((node for node in data["nodes"] if node.get("id") == 69), None)
    if show_text is not None:
        show_text["pos"] = [1630.7369202072184, 1492.0]

    save_group = next(group for group in data["groups"] if group["title"] == SAVE_GROUP)
    save_group["bounding"][3] = max(float(save_group["bounding"][3]), 1400.0)

    data["last_node_id"] = next_id
    WORKFLOW.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Patched {WORKFLOW.name}: Krea 2 save modes and look-tag properties")


if __name__ == "__main__":
    main()
