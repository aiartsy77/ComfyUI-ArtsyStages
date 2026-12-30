"""Insert STRING→COMBO bridges between sampler bus Get nodes and KSampler."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[1] / "workflows" / "image" / "generate" / "gen_krea_2_cards_face_upscale.json"
SAMPLER_ID = 32
SAMPLER_BRIDGE = "ArtsyStages_StringToSamplerName"
SCHEDULER_BRIDGE = "ArtsyStages_StringToScheduler"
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


def node_by_title(data: dict, title: str) -> dict:
    return next(node for node in data["nodes"] if node.get("title") == title)


def remove_link(data: dict, link_id: int) -> None:
    data["links"] = [link for link in data["links"] if link[0] != link_id]
    for node in data["nodes"]:
        for output in node.get("outputs", []):
            links = output.get("links")
            if isinstance(links, list) and link_id in links:
                links.remove(link_id)
        for inp in node.get("inputs", []):
            if inp.get("link") == link_id:
                inp["link"] = None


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


def make_bridge(node_id: int, type_: str, title: str, pos: list[float]) -> dict:
    input_name = "sampler_name" if type_ == SAMPLER_BRIDGE else "scheduler"
    return {
        "id": node_id,
        "type": type_,
        "pos": pos,
        "size": [240, 58],
        "flags": {"collapsed": True},
        "order": 90,
        "mode": 0,
        "properties": artsy_props(type_),
        "inputs": [{"name": input_name, "type": "STRING", "link": None}],
        "outputs": [{"name": input_name, "type": "COMBO", "links": []}],
        "title": title,
        "widgets_values": [],
    }


def main() -> None:
    data = json.loads(WORKFLOW.read_text(encoding="utf-8"))
    if any(node.get("type") == SAMPLER_BRIDGE for node in data["nodes"]):
        print("Krea sampler COMBO bridges already present")
        return

    get_sampler = node_by_title(data, "Get_sampler_name")
    get_scheduler = node_by_title(data, "Get_scheduler")
    sampler = node_by_id(data, SAMPLER_ID)

    sampler_link = next(
        (inp.get("link") for inp in sampler["inputs"] if inp.get("name") == "sampler_name"),
        None,
    )
    scheduler_link = next(
        (inp.get("link") for inp in sampler["inputs"] if inp.get("name") == "scheduler"),
        None,
    )
    if sampler_link is not None:
        remove_link(data, sampler_link)
    if scheduler_link is not None:
        remove_link(data, scheduler_link)

    next_id = int(data.get("last_node_id") or 0) + 1
    sampler_bridge_id = next_id
    next_id += 1
    scheduler_bridge_id = next_id

    sx, sy = get_sampler["pos"]
    data["nodes"].append(
        make_bridge(sampler_bridge_id, SAMPLER_BRIDGE, "Sampler Name", [float(sx) + 240, float(sy)])
    )
    zx, zy = get_scheduler["pos"]
    data["nodes"].append(
        make_bridge(scheduler_bridge_id, SCHEDULER_BRIDGE, "Scheduler", [float(zx) + 240, float(zy)])
    )

    add_link(data, get_sampler["id"], 0, sampler_bridge_id, 0, "STRING")
    add_link(data, sampler_bridge_id, 0, SAMPLER_ID, 4, "COMBO")
    add_link(data, get_scheduler["id"], 0, scheduler_bridge_id, 0, "STRING")
    add_link(data, scheduler_bridge_id, 0, SAMPLER_ID, 5, "COMBO")

    data["last_node_id"] = next_id
    WORKFLOW.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Patched {WORKFLOW.name}: sampler/scheduler COMBO bridges")


if __name__ == "__main__":
    main()