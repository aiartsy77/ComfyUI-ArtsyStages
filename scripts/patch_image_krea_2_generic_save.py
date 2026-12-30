"""Replace Illustrious save labels/path on the Krea 2 workflow with a generic property chain."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[1] / "workflows" / "image" / "generate" / "gen_krea_2_cards_face_upscale.json"
KREA_CKPT = "krea2/hyphoria_krea2_int8_convrot.safetensors"
UE = {"widget_ue_connectable": {}, "version": "8.0.1", "input_ue_unconnectable": {}}
OLD_LABELS_ID = 66
OLD_PATH_ID = 67
SAVE_ID = 68
GET_SEED_ID = 64
GET_IMAGE_ID = 65
DROP_LINKS = {54, 55, 57, 58}

PROPERTIES = (
    ("model", "widget", "krea_2"),
    ("checkpoint", "widget", KREA_CKPT),
    ("seed", "integer", "seed"),
    ("width", "integer", "width"),
    ("height", "integer", "height"),
    ("sampler_prompt", "text", "sampler_prompt"),
    ("sampler_negative", "text", "sampler_negative"),
    ("face_enabled", "flag", "face_enabled"),
    ("face_prompt", "text", "face_prompt"),
    ("face_negative", "text", "face_negative"),
    ("upscale_enabled", "flag", "upscale_enabled"),
    ("upscale_prompt", "text", "upscale_prompt"),
    ("upscale_negative", "text", "upscale_negative"),
)
GET_TYPES = {
    "width": "INT",
    "height": "INT",
    "sampler_prompt": "STRING",
    "sampler_negative": "STRING",
    "face_enabled": "BOOLEAN",
    "face_prompt": "STRING",
    "face_negative": "STRING",
    "upscale_enabled": "BOOLEAN",
    "upscale_prompt": "STRING",
    "upscale_negative": "STRING",
}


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


def make_get(node_id: int, name: str, typ: str, pos: list[float]) -> dict:
    return {
        "id": node_id,
        "type": "GetNode",
        "pos": pos,
        "size": [214, 60],
        "flags": {"collapsed": True},
        "order": 30,
        "mode": 0,
        "properties": get_props(),
        "inputs": [],
        "outputs": [{"name": typ, "type": typ, "links": []}],
        "title": f"Get_{name}",
        "widgets_values": [name],
        "widgets_values_named": {"Constant": name},
    }


def make_empty(node_id: int, pos: list[float]) -> dict:
    return {
        "id": node_id,
        "type": "ArtsyStages_EmptySaveLabels",
        "pos": pos,
        "size": [240, 60],
        "flags": {},
        "order": 56,
        "mode": 0,
        "properties": artsy_props("ArtsyStages_EmptySaveLabels"),
        "inputs": [],
        "outputs": [{"name": "labels", "type": "SAVE_LABELS", "links": []}],
        "title": "Empty Save Labels",
    }


def make_add(node_id: int, key: str, value: str, pos: list[float]) -> dict:
    return {
        "id": node_id,
        "type": "ArtsyStages_AddSaveProperty",
        "pos": pos,
        "size": [300, 120],
        "flags": {"collapsed": True},
        "order": 56,
        "mode": 0,
        "properties": artsy_props("ArtsyStages_AddSaveProperty"),
        "inputs": [
            {"name": "key", "type": "STRING", "widget": {"name": "key"}, "link": None},
            {"name": "value", "type": "STRING", "widget": {"name": "value"}, "link": None},
            {"name": "labels", "shape": 7, "type": "SAVE_LABELS", "link": None},
            {"name": "text", "shape": 7, "type": "STRING", "link": None},
            {"name": "integer", "shape": 7, "type": "INT", "link": None},
            {"name": "number", "shape": 7, "type": "FLOAT", "link": None},
            {"name": "flag", "shape": 7, "type": "BOOLEAN", "link": None},
        ],
        "outputs": [{"name": "labels", "type": "SAVE_LABELS", "links": []}],
        "title": key,
        "widgets_values": [key, value],
        "widgets_values_named": {"key": key, "value": value},
    }


def make_path(node_id: int, pos: list[float]) -> dict:
    return {
        "id": node_id,
        "type": "ArtsyStages_ResolveGenericSavePath",
        "pos": pos,
        "size": [320, 140],
        "flags": {},
        "order": 63,
        "mode": 0,
        "properties": artsy_props("ArtsyStages_ResolveGenericSavePath"),
        "inputs": [
            {"name": "labels", "type": "SAVE_LABELS", "link": None},
            {"name": "path", "type": "STRING", "widget": {"name": "path"}, "link": None},
            {"name": "filename", "type": "STRING", "widget": {"name": "filename"}, "link": None},
            {"name": "root", "type": "STRING", "widget": {"name": "root"}, "link": None},
        ],
        "outputs": [
            {"name": "full_path", "type": "STRING", "links": []},
            {"name": "directory", "type": "STRING", "links": []},
            {"name": "filename", "type": "STRING", "links": []},
        ],
        "title": "Resolve Generic Save Path",
        "widgets_values": ["krea2", "character", "{character}", "{tag}_{seed}", ""],
        "widgets_values_named": {
            "profile": "krea2",
            "mode": "character",
            "path": "{character}",
            "filename": "{tag}_{seed}",
            "root": "",
        },
    }


def main() -> None:
    data = json.loads(WORKFLOW.read_text(encoding="utf-8"))
    if any(node["id"] == OLD_LABELS_ID and node["type"] == "ArtsyStages_EmptySaveLabels" for node in data["nodes"]):
        print("Krea workflow already uses generic save nodes")
        return
    if not any(node["id"] == OLD_LABELS_ID and node["type"] == "ArtsyStages_ResolveSaveLabels" for node in data["nodes"]):
        raise SystemExit("Expected Resolve Save Labels node 66 on the Krea workflow")

    data["nodes"] = [node for node in data["nodes"] if node["id"] not in {OLD_LABELS_ID, OLD_PATH_ID}]
    data["links"] = [link for link in data["links"] if link[0] not in DROP_LINKS]

    get_seed = node_by_id(data, GET_SEED_ID)
    get_seed["outputs"][0]["links"] = []
    save_image = node_by_id(data, SAVE_ID)
    save_image["inputs"][1]["link"] = None
    save_image["inputs"][2]["link"] = None

    next_id = int(data.get("last_node_id") or 0)
    get_x = 963.0524472060181
    add_x = 1207.3730324950773
    get_y = 566.0
    add_y = 338.0
    get_ids: dict[str, int] = {"seed": GET_SEED_ID}

    next_id += 1
    empty_id = next_id
    data["nodes"].append(make_empty(empty_id, [add_x, add_y]))
    add_y += 80

    prev_labels = empty_id
    for key, source, payload in PROPERTIES:
        if source != "widget" and payload not in get_ids:
            next_id += 1
            get_ids[payload] = next_id
            data["nodes"].append(make_get(next_id, payload, GET_TYPES[payload], [get_x, get_y]))
            get_y += 68
        next_id += 1
        add_id = next_id
        widget_value = payload if source == "widget" else ""
        data["nodes"].append(make_add(add_id, key, widget_value, [add_x, add_y]))
        add_link(data, prev_labels, 0, add_id, 2, "SAVE_LABELS")
        if source == "text":
            add_link(data, get_ids[payload], 0, add_id, 3, "STRING")
        elif source == "integer":
            add_link(data, get_ids[payload], 0, add_id, 4, "INT")
        elif source == "flag":
            add_link(data, get_ids[payload], 0, add_id, 6, "BOOLEAN")
        prev_labels = add_id
        add_y += 78

    next_id += 1
    path_id = next_id
    data["nodes"].append(make_path(path_id, [1548.0, 338.0]))
    add_link(data, prev_labels, 0, path_id, 0, "SAVE_LABELS")
    add_link(data, path_id, 0, SAVE_ID, 1, "STRING")
    add_link(data, prev_labels, 0, SAVE_ID, 2, "SAVE_LABELS")

    data["last_node_id"] = next_id
    show_text = node_by_id(data, 69)
    show_text["pos"] = [1630.7369202072182, 1490.0]
    save_group = next(group for group in data["groups"] if group["title"] == "Save")
    save_group["bounding"] = [903.3748311438962, 283.77209159542576, 1504.5568517395968, 1340.0]
    seed_widgets = data.get("seed_widgets")
    if isinstance(seed_widgets, dict):
        seed_widgets.pop(str(OLD_LABELS_ID), None)

    WORKFLOW.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Patched {WORKFLOW.name}: generic save chain ({len(PROPERTIES)} properties)")


if __name__ == "__main__":
    main()
