"""Fix upscale backend workflow layout, flags node, and save wiring."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[1] / "workflows" / "sampler_polish_upscale_face_eye.json"

UE = {"widget_ue_connectable": {}, "version": "8.0.1", "input_ue_unconnectable": {}}

GROUP_TITLES = [
    "Upscale Krea 2",
    "Upscale Krea 2 Turbo",
    "Upscale MOSS",
    "Upscale Flux Dev",
    "Upscale Flux 2 Klein",
    "Upscale Flux 2 Klein Base 9B",
    "Upscale Flux 2 Klein 4B",
    "Upscale Flux 2 Klein Base 4B",
    "Upscale MiniMax H3 Image",
]

CHECKPOINT_LAYOUT = {
    "ImageScale": (40, 70, 280, 140),
    "CheckpointLoaderSimple": (40, 250, 380, 110),
    "CLIPTextEncode_pos": (460, 70, 360, 140),
    "CLIPTextEncode_neg": (460, 250, 360, 130),
    "VAEEncode": (860, 70, 230, 70),
    "KSampler": (860, 190, 330, 490),
    "VAEDecode": (1230, 90, 230, 70),
}

H3_LAYOUT = {
    392: (40, 70),
    393: (40, 250),
    394: (480, 250),
    395: (40, 390),
    396: (480, 390),
    397: (860, 70),
    398: (860, 320),
    399: (1260, 70),
    400: (1630, 100),
}

FLAG_OUTPUTS = [
    "group_illustrious",
    "group_krea_2",
    "group_krea_2_turbo",
    "group_h3_image",
    "group_moss",
    "group_flux_dev",
    "group_flux_2_klein",
    "group_flux_2_klein_base_9b",
    "group_flux_2_klein_4b",
    "group_flux_2_klein_base_4b",
]


def node_by_id(nodes: list[dict], node_id: int) -> dict:
    return next(node for node in nodes if node["id"] == node_id)


def add_link(data: dict, src: int, src_slot: int, dst: int, dst_slot: int, typ: str) -> int:
    data["last_link_id"] = int(data["last_link_id"]) + 1
    lid = data["last_link_id"]
    data["links"].append([lid, src, src_slot, dst, dst_slot, typ])
    src_node = node_by_id(data["nodes"], src)
    src_node["outputs"][src_slot].setdefault("links", [])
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


def layout_checkpoint_group(nodes: list[dict], group_nodes: list[dict], gx: float, gy: float) -> None:
    encodes = [n for n in group_nodes if n["type"] == "CLIPTextEncode"]
    encodes.sort(key=lambda n: n["pos"][1])
    mapping = {
        "ImageScale": CHECKPOINT_LAYOUT["ImageScale"],
        "CheckpointLoaderSimple": CHECKPOINT_LAYOUT["CheckpointLoaderSimple"],
        "VAEEncode": CHECKPOINT_LAYOUT["VAEEncode"],
        "KSampler": CHECKPOINT_LAYOUT["KSampler"],
        "VAEDecode": CHECKPOINT_LAYOUT["VAEDecode"],
    }
    for node in group_nodes:
        if node["type"] == "CLIPTextEncode":
            key = "CLIPTextEncode_pos" if node is encodes[0] else "CLIPTextEncode_neg"
            x, y, w, h = CHECKPOINT_LAYOUT[key]
        elif node["type"] in mapping:
            x, y, w, h = mapping[node["type"]]
        else:
            continue
        node["pos"] = [gx + x, gy + y]
        node["size"] = [w, h]


def main() -> None:
    data = json.loads(WORKFLOW.read_text(encoding="utf-8"))
    nodes = data["nodes"]
    by_id = {n["id"]: n for n in nodes}

    # Slim control outputs.
    control = by_id[282]
    control["size"] = [280, 130]
    control["outputs"] = [
        {"name": "enabled", "type": "BOOLEAN", "slot_index": 0, "links": [106, 307]},
        {"name": "strength", "type": "STRING", "slot_index": 1, "links": [308]},
        {"name": "backend", "type": "STRING", "slot_index": 2, "links": [412]},
    ]
    control.setdefault("widgets_values_named", {})["backend"] = "Illustrious"

    drop_links(data, lambda link: link[1] == 282 and link[2] >= 3)

    flags_id = int(data["last_node_id"]) + 1
    data["last_node_id"] = flags_id
    flags = {
        "id": flags_id,
        "type": "ArtsyStages_UpscaleBackendFlags",
        "pos": [1896, 3540],
        "size": [280, 220],
        "flags": {},
        "order": 0,
        "mode": 0,
        "properties": {
            "Node name for S&R": "ArtsyStages_UpscaleBackendFlags",
            "ue_properties": deepcopy(UE),
        },
        "inputs": [
            {"name": "enabled", "type": "BOOLEAN", "link": None},
            {"name": "backend", "type": "STRING", "link": None},
        ],
        "outputs": [
            {"name": name, "type": "BOOLEAN", "slot_index": index, "links": []}
            for index, name in enumerate(FLAG_OUTPUTS)
        ],
        "title": "Upscale Backend Flags",
        "color": "#2a363b",
        "bgcolor": "#3f5159",
    }
    nodes.append(flags)
    by_id[flags_id] = flags

    add_link(data, 282, 0, flags_id, 0, "BOOLEAN")
    add_link(data, 282, 2, flags_id, 1, "STRING")
    for slot in range(10):
        add_link(data, flags_id, slot, 349, slot + 1, "BOOLEAN")
    add_link(data, flags_id, 0, 58, 3, "BOOLEAN")

    save = by_id[113]
    if not any(inp.get("name") == "upscale_backend" for inp in save["inputs"]):
        save["inputs"].append(
            {"name": "upscale_backend", "shape": 7, "type": "STRING", "link": None}
        )
    add_link(data, 282, 2, 113, len(save["inputs"]) - 1, "STRING")

    # Shared helper nodes sit above the first backend group.
    by_id[347]["pos"] = [6980, 1680]
    by_id[348]["pos"] = [7320, 1680]

    group_x = 6940
    group_w = 1920
    group_h = 860
    first_y = 1960
    step = 940
    groups = {g["title"]: g for g in data["groups"]}
    for index, title in enumerate(GROUP_TITLES):
        gy = first_y + index * step
        group = groups[title]
        group["bounding"] = [group_x, gy, group_w, group_h]
        members = [
            node
            for node in nodes
            if group_x <= node["pos"][0] <= group_x + group_w
            and (first_y + index * 900 - 40) <= node["pos"][1] <= (first_y + index * 900 + 800)
        ]
        # After first layout pass, members may already have moved; match by id ranges instead.
        if title == "Upscale MiniMax H3 Image":
            for node_id, (x, y) in H3_LAYOUT.items():
                by_id[node_id]["pos"] = [group_x + x, gy + y]
            by_id[399]["size"] = [330, 490]
            by_id[397]["size"] = [360, 220]
        else:
            start_id = 350 + index * 7
            members = [by_id[nid] for nid in range(start_id, start_id + 7)]
            layout_checkpoint_group(nodes, members, group_x, gy)

    WORKFLOW.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"Updated {WORKFLOW} flags={flags_id} last_link={data['last_link_id']}")


if __name__ == "__main__":
    main()
