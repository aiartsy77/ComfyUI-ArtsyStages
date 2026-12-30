"""Give each non-Illustrious upscale group its own UpscaleBackendLoras node."""

from __future__ import annotations

import json
import sys
from copy import deepcopy
from pathlib import Path

DEFAULT_WORKFLOW = Path(__file__).resolve().parents[1] / "workflows" / "image" / "generate" / "gen_illustrious_cards_polish_upscale_face_eye.json"

# group title -> ApplyLoraStack node id (Krea 2 already customized by the user)
BACKEND_GROUPS = [
    ("Upscale Krea 2 Turbo", 507, "Upscale LoRAs Krea 2 Turbo"),
    ("Upscale MOSS", 508, "Upscale LoRAs MOSS"),
    ("Upscale Flux Dev", 509, "Upscale LoRAs Flux Dev"),
    ("Upscale Flux 2 Klein 9B", 510, "Upscale LoRAs Flux 2 Klein 9B"),
    ("Upscale MiniMax H3 Image", 511, "Upscale LoRAs MiniMax H3"),
    ("Upscale Flux 2 Klein Base 9B", 512, "Upscale LoRAs Flux 2 Klein Base 9B"),
    ("Upscale Flux 2 Klein 4B", 513, "Upscale LoRAs Flux 2 Klein 4B"),
    ("Upscale Flux 2 Klein Base 4B", 514, "Upscale LoRAs Flux 2 Klein Base 4B"),
]

UE = {"widget_ue_connectable": {}, "version": "8.0.1", "input_ue_unconnectable": {}}
LORA_SIZE = [400, 340]
APPLY_SIZE = [320, 262]
PAD = 24


def node_by_id(nodes: list[dict], node_id: int) -> dict:
    return next(node for node in nodes if node["id"] == node_id)


def group_by_title(groups: list[dict], title: str) -> dict:
    return next(group for group in groups if group.get("title") == title)


def in_group(node: dict, group: dict) -> bool:
    gx, gy, gw, gh = group["bounding"]
    nx, ny = node["pos"]
    return gx <= nx <= gx + gw and gy <= ny <= gy + gh


def node_bottom(node: dict) -> float:
    height = (node.get("size") or [200, 80])[1]
    return float(node["pos"][1]) + float(height)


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


def already_patched(nodes: list[dict], title: str) -> bool:
    return any(node.get("title") == title for node in nodes)


def patch_workflow(path: Path) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    nodes: list[dict] = data["nodes"]
    groups: list[dict] = data["groups"]

    for group_title, apply_id, lora_title in BACKEND_GROUPS:
        if already_patched(nodes, lora_title):
            print(f"Skip {group_title}: {lora_title} already present")
            continue

        group = group_by_title(groups, group_title)
        apply_node = node_by_id(nodes, apply_id)
        if apply_node.get("type") != "ArtsyStages_ApplyLoraStack":
            raise SystemExit(f"Node {apply_id} is not ApplyLoraStack")

        members = [node for node in nodes if in_group(node, group) and node["id"] != apply_id]
        content_bottom = max((node_bottom(node) for node in members), default=group["bounding"][1] + 200)
        gx, gy, gw, gh = group["bounding"]
        row_y = content_bottom + PAD
        lora_x = gx + PAD
        apply_x = lora_x + LORA_SIZE[0] + PAD

        data["last_node_id"] = int(data["last_node_id"]) + 1
        lora_id = int(data["last_node_id"])
        mode = int(apply_node.get("mode") or 0)
        lora_node = {
            "id": lora_id,
            "type": "ArtsyStages_UpscaleBackendLoras",
            "pos": [lora_x, row_y],
            "size": list(LORA_SIZE),
            "flags": {},
            "order": 0,
            "mode": mode,
            "properties": {
                "Node name for S&R": "ArtsyStages_UpscaleBackendLoras",
                "ue_properties": deepcopy(UE),
            },
            "inputs": [],
            "outputs": [
                {"name": "loras", "type": "LORA_STACK", "slot_index": 0, "links": []},
                {"name": "summary", "type": "STRING", "slot_index": 1, "links": []},
            ],
            "title": lora_title,
            "widgets_values": ["", 1.0, "", 1.0, "", 1.0, "", 1.0, ""],
            "widgets_values_named": {
                "lora_1": "",
                "weight_1": 1.0,
                "lora_2": "",
                "weight_2": 1.0,
                "lora_3": "",
                "weight_3": 1.0,
                "lora_4": "",
                "weight_4": 1.0,
                "extra": "",
            },
            "color": "#323",
            "bgcolor": "#535",
        }
        nodes.append(lora_node)

        apply_node["pos"] = [apply_x, row_y]
        apply_node["size"] = list(APPLY_SIZE)

        old_loras_link = apply_node["inputs"][2].get("link")
        if old_loras_link is not None:
            drop_link(data, old_loras_link)
        add_link(data, lora_id, 0, apply_id, 2, "LORA_STACK")

        needed_height = (row_y + LORA_SIZE[1] + PAD) - gy
        needed_width = (apply_x + APPLY_SIZE[0] + PAD) - gx
        group["bounding"] = [gx, gy, max(gw, needed_width), max(gh, needed_height)]
        print(
            f"{group_title}: lora={lora_id} apply={apply_id} "
            f"row_y={row_y:.1f} group={group['bounding']}"
        )

    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"Updated {path}")


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_WORKFLOW
    patch_workflow(path)


if __name__ == "__main__":
    main()
