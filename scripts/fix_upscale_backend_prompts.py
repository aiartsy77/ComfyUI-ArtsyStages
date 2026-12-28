"""Make upscale prompt resolving independent of the Illustrious upscale group."""

from __future__ import annotations

import json
import sys
from copy import deepcopy
from pathlib import Path

DEFAULT_WORKFLOWS = [
    Path(__file__).resolve().parents[1] / "workflows" / "sampler_polish_upscale_face_eye.json",
    Path(r"D:\ai\ComfyUI_windows_portable\ComfyUI\user\default\workflows\sampler_polish_upscale_face_eye.json"),
]
UE = {"widget_ue_connectable": {}, "version": "8.0.1", "input_ue_unconnectable": {}}
KJ_GET = {
    "Node name for S&R": "GetNode",
    "aux_id": "kijai/ComfyUI-KJNodes",
    "ue_properties": deepcopy(UE),
}


def node_by_id(nodes: list[dict], node_id: int) -> dict:
    return next(node for node in nodes if node["id"] == node_id)


def maybe_node(nodes: list[dict], node_id: int) -> dict | None:
    return next((node for node in nodes if node["id"] == node_id), None)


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
    src_node["outputs"][src_slot].setdefault("links", [])
    if src_node["outputs"][src_slot]["links"] is None:
        src_node["outputs"][src_slot]["links"] = []
    if lid not in src_node["outputs"][src_slot]["links"]:
        src_node["outputs"][src_slot]["links"].append(lid)
    dst_node = node_by_id(data["nodes"], dst)
    dst_node["inputs"][dst_slot]["link"] = lid
    return lid


def drop_links(data: dict, pred) -> None:
    keep = []
    dropped = set()
    for link in data["links"]:
        if pred(link):
            dropped.add(link[0])
        else:
            keep.append(link)
    data["links"] = keep
    for node in data["nodes"]:
        for output in node.get("outputs") or []:
            if output.get("links"):
                output["links"] = [lid for lid in output["links"] if lid not in dropped]
        for inp in node.get("inputs") or []:
            if inp.get("link") in dropped:
                inp["link"] = None


def next_node_id(data: dict) -> int:
    data["last_node_id"] = int(data["last_node_id"]) + 1
    return data["last_node_id"]


def make_get(node_id: int, title: str, constant: str, out_type: str, pos: list[float]) -> dict:
    return {
        "id": node_id,
        "type": "GetNode",
        "pos": pos,
        "size": [214, 60],
        "flags": {"collapsed": True},
        "order": 0,
        "mode": 0,
        "properties": deepcopy(KJ_GET),
        "inputs": [],
        "outputs": [{"name": out_type, "type": out_type, "links": []}],
        "title": title,
        "widgets_values": [constant],
        "widgets_values_named": {"Constant": constant},
    }


def rename_upscale_group(data: dict) -> None:
    for group in data["groups"]:
        if group.get("title") == "Upscale":
            group["title"] = "Upscale Illustrious"
    for node in data["nodes"]:
        if node.get("type") != "Group Controller":
            continue
        for control in node.get("properties", {}).get("controls") or []:
            if control.get("key") == "Upscale":
                control["key"] = "Upscale Illustrious"
                control["label"] = "Upscale Illustrious"
        connectable = node.get("properties", {}).get("ue_properties", {}).get("widget_ue_connectable")
        if isinstance(connectable, dict) and "Upscale" in connectable:
            connectable["Upscale Illustrious"] = connectable.pop("Upscale")
        for inp in node.get("inputs") or []:
            if inp.get("name") == "Upscale":
                inp["name"] = "Upscale Illustrious"


def handling_group(data: dict) -> dict:
    return next(group for group in data["groups"] if group["title"] == "Upscale handling")


def already_fixed(data: dict) -> bool:
    return any(node["type"] == "ArtsyStages_ResolveBackendUpscalePrompt" for node in data["nodes"])


def patch_workflow(path: Path) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    if already_fixed(data):
        print(f"{path} already has the backend prompt resolver")
        return

    rename_upscale_group(data)
    handling = handling_group(data)
    hx, hy, hw, hh = handling["bounding"]

    old_fill = maybe_node(data["nodes"], 69)
    fill_pos = list(old_fill["pos"]) if old_fill else [hx + 280, hy + hh - 130]
    drop_ids = {node["id"] for node in data["nodes"] if node["id"] in {69}}
    drop_links(
        data,
        lambda link: link[1] in drop_ids
        or link[3] in drop_ids
        or (link[1] == 442 and link[3] == 72)
        or (link[1] == 68 and link[3] == 69)
        or (link[1] == 206 and link[3] == 69)
        or (link[1] == 69 and link[3] == 338),
    )
    data["nodes"] = [node for node in data["nodes"] if node["id"] not in drop_ids]

    fill_id = next_node_id(data)
    parts_get_id = next_node_id(data)
    resolver_id = next_node_id(data)

    fill = {
        "id": fill_id,
        "type": "ArtsyStages_FillBasePrompt",
        "pos": [5650, 1972],
        "size": [300, 120],
        "flags": {},
        "order": 0,
        "mode": 0,
        "properties": {
            "Node name for S&R": "ArtsyStages_FillBasePrompt",
            "ue_properties": deepcopy(UE),
        },
        "inputs": [
            {"name": "card", "type": "BASE_PROMPT_CARD", "link": None},
            {"name": "scene", "shape": 7, "type": "SCENE", "link": None},
            {"name": "parts", "shape": 7, "type": "PROMPT_PARTS", "link": None},
        ],
        "outputs": [
            {"name": "prompt", "type": "STRING", "slot_index": 0, "links": []},
            {"name": "template", "type": "STRING", "slot_index": 1, "links": []},
            {"name": "missing", "type": "STRING", "slot_index": 2, "links": []},
            {"name": "parts", "type": "PROMPT_PARTS", "slot_index": 3, "links": []},
        ],
        "title": "Upscale Prompt",
        "color": "#223",
        "bgcolor": "#335",
    }

    card_get = maybe_node(data["nodes"], 442)
    if card_get is None:
        card_get_id = next_node_id(data)
        card_get = make_get(card_get_id, "Get_image_base_prompt", "image_base_prompt", "BASE_PROMPT_CARD", [4610.5, 2056])
        data["nodes"].append(card_get)
    else:
        card_get_id = 442
        card_get["title"] = "Get_image_base_prompt"
        card_get["mode"] = 0
        card_get["widgets_values"] = ["image_base_prompt"]
        card_get["widgets_values_named"] = {"Constant": "image_base_prompt"}
        card_get["outputs"] = [{"name": "BASE_PROMPT_CARD", "type": "BASE_PROMPT_CARD", "links": []}]

    parts_get = make_get(
        parts_get_id,
        "Get_base_parts",
        "base_parts",
        "PROMPT_PARTS",
        [hx + 10, fill_pos[1] - 40],
    )
    resolver = {
        "id": resolver_id,
        "type": "ArtsyStages_ResolveBackendUpscalePrompt",
        "pos": fill_pos,
        "size": [320, 150],
        "flags": {},
        "order": 0,
        "mode": 0,
        "properties": {
            "Node name for S&R": "ArtsyStages_ResolveBackendUpscalePrompt",
            "ue_properties": deepcopy(UE),
        },
        "inputs": [
            {"name": "backend", "type": "STRING", "link": None},
            {"name": "card", "type": "BASE_PROMPT_CARD", "link": None},
            {"name": "scene", "shape": 7, "type": "SCENE", "link": None},
            {"name": "character_card", "shape": 7, "type": "CHARACTER_CARD", "link": None},
            {"name": "parts", "shape": 7, "type": "PROMPT_PARTS", "link": None},
            {"name": "extra", "shape": 7, "type": "STRING", "link": None},
        ],
        "outputs": [
            {"name": "prompt", "type": "STRING", "slot_index": 0, "links": []},
            {"name": "missing", "type": "STRING", "slot_index": 1, "links": []},
            {"name": "template_id", "type": "STRING", "slot_index": 2, "links": []},
        ],
        "title": "Backend Upscale Prompt",
        "color": "#223",
        "bgcolor": "#335",
    }
    data["nodes"].extend([fill, parts_get, resolver])

    encode = node_by_id(data["nodes"], 72)
    handling_card = node_by_id(data["nodes"], 206)
    set_prompt = node_by_id(data["nodes"], 338)
    add_link(data, card_get_id, 0, fill_id, 0, "BASE_PROMPT_CARD")
    add_link(data, 68, 0, fill_id, 2, "PROMPT_PARTS")
    add_link(data, fill_id, 0, 72, input_slot(encode, "text"), "STRING")
    add_link(data, handling_card["id"], 0, resolver_id, 0, "BASE_PROMPT_CARD")
    add_link(data, parts_get_id, 0, resolver_id, input_slot(resolver, "parts"), "PROMPT_PARTS")
    add_link(data, resolver_id, 0, set_prompt["id"], 0, "STRING")

    moss_get = maybe_node(data["nodes"], 437)
    if moss_get is not None:
        moss_get["title"] = "Get_upscale_prompt"
        moss_get["widgets_values"] = ["upscale_prompt"]
        moss_get["widgets_values_named"] = {"Constant": "upscale_prompt"}
        moss_get["outputs"][0]["name"] = "STRING"
        moss_get["outputs"][0]["type"] = "STRING"

    bottom = fill_pos[1] + 170
    needed = bottom - hy
    if needed > hh:
        handling["bounding"][3] = needed

    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"Updated {path} fill={fill_id} resolver={resolver_id} last_link={data['last_link_id']}")


def main() -> None:
    paths = [Path(arg) for arg in sys.argv[1:]] or [path for path in DEFAULT_WORKFLOWS if path.is_file()]
    for path in paths:
        patch_workflow(path)


if __name__ == "__main__":
    main()
