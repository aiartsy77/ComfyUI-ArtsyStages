"""Wire Face detailer Get_scheduler through FaceDetailer scheduler COMBO bridge."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[1] / "workflows" / "image" / "generate" / "gen_krea_2_cards_face_upscale.json"
FACE_DETAILER_ID = 49
BRIDGE = "ArtsyStages_StringToFaceDetailerScheduler"
UE = {"widget_ue_connectable": {}, "version": "8.0.1", "input_ue_unconnectable": {}}


def artsy_props(name: str) -> dict:
    return {
        "aux_id": "aiartsy77/ComfyUI-ArtsyStages",
        "ver": "0.49.3",
        "Node name for S&R": name,
        "cnr_id": "",
        "ue_properties": deepcopy(UE),
    }


def node_by_id(data: dict, node_id: int) -> dict:
    return next(node for node in data["nodes"] if node["id"] == node_id)


def face_get_scheduler(data: dict) -> dict:
    """Return the Get_scheduler prepared for FaceDetailer (not the KSampler one)."""
    candidates = [
        node
        for node in data["nodes"]
        if node.get("title") == "Get_scheduler" and node.get("type") == "GetNode"
    ]
    for node in candidates:
        outputs = node.get("outputs") or []
        links = outputs[0].get("links") if outputs else None
        if links == []:
            return node
    if len(candidates) == 1:
        return candidates[0]
    raise RuntimeError("Could not find unused Get_scheduler for Face detailer")


def facedetailer_scheduler_slot(face: dict) -> int:
    for index, inp in enumerate(face.get("inputs", [])):
        if inp.get("name") == "scheduler":
            return index
    sampler_idx = next(
        i for i, inp in enumerate(face["inputs"]) if inp.get("name") == "sampler_name"
    )
    face["inputs"].insert(
        sampler_idx + 1,
        {
            "name": "scheduler",
            "type": "COMBO",
            "widget": {"name": "scheduler"},
            "link": None,
        },
    )
    return sampler_idx + 1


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
    links.append(link_id)
    dst_node = node_by_id(data, dst)
    dst_node["inputs"][dst_slot]["link"] = link_id
    return link_id


def main() -> None:
    data = json.loads(WORKFLOW.read_text(encoding="utf-8"))
    if any(node.get("type") == BRIDGE for node in data["nodes"]):
        print("FaceDetailer scheduler bridge already present")
        return

    get_scheduler = face_get_scheduler(data)
    face = node_by_id(data, FACE_DETAILER_ID)
    scheduler_slot = facedetailer_scheduler_slot(face)

    next_id = int(data.get("last_node_id") or 0) + 1
    bridge_id = next_id
    gx, gy = get_scheduler["pos"]
    data["nodes"].append(
        {
            "id": bridge_id,
            "type": BRIDGE,
            "pos": [float(gx) + 240, float(gy)],
            "size": [280, 58],
            "flags": {"collapsed": True},
            "order": 75,
            "mode": 0,
            "properties": artsy_props(BRIDGE),
            "inputs": [{"name": "scheduler", "type": "STRING", "link": None}],
            "outputs": [{"name": "scheduler", "type": "COMBO", "links": []}],
            "title": "Face Scheduler",
            "widgets_values": [],
        }
    )

    add_link(data, get_scheduler["id"], 0, bridge_id, 0, "STRING")
    add_link(data, bridge_id, 0, FACE_DETAILER_ID, scheduler_slot, "COMBO")

    data["last_node_id"] = bridge_id
    WORKFLOW.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Patched {WORKFLOW.name}: FaceDetailer scheduler bridge")


if __name__ == "__main__":
    main()