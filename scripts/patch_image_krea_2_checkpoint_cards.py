"""Wire checkpoint cards, overrides, and card loader into the Krea 2 workflow."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[1] / "workflows" / "image" / "generate" / "gen_krea_2_cards_face_upscale.json"
DEFAULT_CARD = "hyphoria_krea2.yaml"
UE = {"widget_ue_connectable": {}, "version": "8.0.1", "input_ue_unconnectable": {}}
LOADER_ID = 23
SAMPLER_ID = 32
CHECKPOINT_SAVE_ID = 72


def artsy_props(name: str) -> dict:
    return {
        "aux_id": "aiartsy77/ComfyUI-ArtsyStages",
        "ver": "0.49.3",
        "Node name for S&R": name,
        "cnr_id": "",
        "ue_properties": deepcopy(UE),
    }


def get_props(previous: str | None = None) -> dict:
    data = {
        "Node name for S&R": "GetNode",
        "aux_id": "kijai/ComfyUI-KJNodes",
        "ue_properties": deepcopy(UE),
    }
    if previous:
        data["previousName"] = previous
    return data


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
        "order": 20,
        "mode": 0,
        "properties": get_props(),
        "inputs": [],
        "outputs": [{"name": typ, "type": typ, "links": []}],
        "title": f"Get_{name}",
        "widgets_values": [name],
        "widgets_values_named": {"Constant": name},
    }


def make_set(node_id: int, name: str, typ: str, pos: list[float]) -> dict:
    return {
        "id": node_id,
        "type": "SetNode",
        "pos": pos,
        "size": [214, 60],
        "flags": {"collapsed": True},
        "order": 20,
        "mode": 0,
        "properties": get_props(name),
        "inputs": [{"name": typ, "type": typ, "link": None}],
        "outputs": [{"name": "*", "type": "*", "links": None}],
        "title": f"Set_{name}",
        "widgets_values": [name],
        "widgets_values_named": {"Constant": name},
    }


def retarget_link(data: dict, link_id: int, dst_slot: int) -> None:
    for link in data["links"]:
        if link[0] == link_id:
            link[3] = SAMPLER_ID
            link[4] = dst_slot
            return
    raise SystemExit(f"Missing sampler link {link_id}")


def main() -> None:
    data = json.loads(WORKFLOW.read_text(encoding="utf-8"))
    if any(node.get("type") == "ArtsyStages_SelectCheckpointCard" for node in data["nodes"]):
        print("Krea workflow already uses checkpoint cards")
        return

    loader = node_by_id(data, LOADER_ID)
    if loader.get("type") != "CheckpointLoaderSimple":
        raise SystemExit("Expected CheckpointLoaderSimple node 23")

    loader["type"] = "ArtsyStages_LoadCheckpointCard"
    loader["title"] = "Load Checkpoint Card"
    loader["size"] = [380, 120]
    loader["properties"] = artsy_props("ArtsyStages_LoadCheckpointCard")
    loader["inputs"] = [{"name": "card", "type": "CHECKPOINT_CARD", "link": None}]
    loader["outputs"] = [
        {"name": "model", "type": "MODEL", "links": loader["outputs"][0].get("links") or []},
        {"name": "clip", "type": "CLIP", "links": loader["outputs"][1].get("links") or []},
        {"name": "vae", "type": "VAE", "links": loader["outputs"][2].get("links") or []},
        {"name": "checkpoint", "type": "STRING", "links": []},
    ]
    loader.pop("widgets_values", None)
    loader.pop("widgets_values_named", None)

    sampler = node_by_id(data, SAMPLER_ID)
    sampler["inputs"] = [
        {"name": "model", "type": "MODEL", "link": 14},
        {"name": "seed", "type": "INT", "widget": {"name": "seed"}, "link": 15},
        {"name": "steps", "type": "INT", "widget": {"name": "steps"}, "link": None},
        {"name": "cfg", "type": "FLOAT", "widget": {"name": "cfg"}, "link": None},
        {"name": "sampler_name", "type": "COMBO", "widget": {"name": "sampler_name"}, "link": None},
        {"name": "scheduler", "type": "COMBO", "widget": {"name": "scheduler"}, "link": None},
        {"name": "positive", "type": "CONDITIONING", "link": 20},
        {"name": "negative", "type": "CONDITIONING", "link": 21},
        {"name": "latent_image", "type": "LATENT", "link": 24},
    ]
    sampler["widgets_values"] = [0, "fixed", 8, 1, "er_sde", "beta", 1]
    sampler["widgets_values_named"] = {
        "seed": 0,
        "control_after_generate": "fixed",
        "steps": 8,
        "cfg": 1,
        "sampler_name": "er_sde",
        "scheduler": "beta",
        "denoise": 1,
    }
    retarget_link(data, 20, 6)
    retarget_link(data, 21, 7)
    retarget_link(data, 24, 8)

    next_id = int(data.get("last_node_id") or 0)
    next_id += 1
    select_id = next_id
    data["nodes"].append(
        {
            "id": select_id,
            "type": "ArtsyStages_SelectCheckpointCard",
            "pos": [1330.0, -120.0],
            "size": [340, 140],
            "flags": {},
            "order": 8,
            "mode": 0,
            "properties": artsy_props("ArtsyStages_SelectCheckpointCard"),
            "inputs": [
                {"name": "family", "type": "STRING", "widget": {"name": "family"}, "link": None},
                {"name": "card", "type": "STRING", "widget": {"name": "card"}, "link": None},
            ],
            "outputs": [
                {"name": "card", "type": "CHECKPOINT_CARD", "links": []},
                {"name": "summary", "type": "STRING", "links": []},
            ],
            "title": "Select Checkpoint Card",
            "widgets_values": ["krea_2", DEFAULT_CARD],
            "widgets_values_named": {"family": "krea_2", "card": DEFAULT_CARD},
        }
    )
    next_id += 1
    override_id = next_id
    data["nodes"].append(
        {
            "id": override_id,
            "type": "ArtsyStages_OverrideCheckpointSettings",
            "pos": [1700.0, -120.0],
            "size": [340, 360],
            "flags": {},
            "order": 9,
            "mode": 0,
            "properties": artsy_props("ArtsyStages_OverrideCheckpointSettings"),
            "inputs": [{"name": "card", "type": "CHECKPOINT_CARD", "link": None}],
            "outputs": [
                {"name": "card", "type": "CHECKPOINT_CARD", "links": []},
                {"name": "steps", "type": "INT", "links": []},
                {"name": "cfg", "type": "FLOAT", "links": []},
                {"name": "sampler_name", "type": "STRING", "links": []},
                {"name": "scheduler", "type": "STRING", "links": []},
                {"name": "checkpoint", "type": "STRING", "links": []},
            ],
            "title": "Override Checkpoint Settings",
            "widgets_values": [False, "euler", False, "simple", False, 1.0, False, 8],
            "widgets_values_named": {
                "override_sampler": False,
                "sampler": "euler",
                "override_scheduler": False,
                "scheduler": "simple",
                "override_cfg": False,
                "cfg": 1.0,
                "override_steps": False,
                "steps": 8,
            },
        }
    )

    set_specs = (
        ("checkpoint_card", "CHECKPOINT_CARD", 0),
        ("steps", "INT", 1),
        ("cfg", "FLOAT", 2),
        ("sampler_name", "STRING", 3),
        ("scheduler", "STRING", 4),
        ("checkpoint", "STRING", 5),
    )
    set_ids: dict[str, int] = {}
    set_y = -120.0
    for name, typ, _slot in set_specs:
        next_id += 1
        set_ids[name] = next_id
        data["nodes"].append(make_set(next_id, name, typ, [2159.0, set_y]))
        set_y += 68.0

    get_card_id = 0
    get_ids: dict[str, int] = {}
    next_id += 1
    get_card_id = next_id
    data["nodes"].append(make_get(get_card_id, "checkpoint_card", "CHECKPOINT_CARD", [2503.0, -1210.0]))
    get_y = -700.0
    for name, typ in (
        ("steps", "INT"),
        ("cfg", "FLOAT"),
        ("sampler_name", "STRING"),
        ("scheduler", "STRING"),
    ):
        next_id += 1
        get_ids[name] = next_id
        data["nodes"].append(make_get(next_id, name, typ, [3050.0, get_y]))
        get_y += 68.0

    next_id += 1
    save_get_id = next_id
    data["nodes"].append(make_get(save_get_id, "checkpoint", "STRING", [963.0524472060181, 448.0]))

    add_link(data, select_id, 0, override_id, 0, "CHECKPOINT_CARD")
    for name, typ, slot in set_specs:
        add_link(data, override_id, slot, set_ids[name], 0, typ)
    add_link(data, get_card_id, 0, LOADER_ID, 0, "CHECKPOINT_CARD")
    add_link(data, get_ids["steps"], 0, SAMPLER_ID, 2, "INT")
    add_link(data, get_ids["cfg"], 0, SAMPLER_ID, 3, "FLOAT")
    next_id += 1
    sampler_bridge_id = next_id
    next_id += 1
    scheduler_bridge_id = next_id
    for bridge_id, bridge_type, title, get_key, input_name, dst_slot in (
        (
            sampler_bridge_id,
            "ArtsyStages_StringToSamplerName",
            "Sampler Name",
            "sampler_name",
            "sampler_name",
            4,
        ),
        (
            scheduler_bridge_id,
            "ArtsyStages_StringToScheduler",
            "Scheduler",
            "scheduler",
            "scheduler",
            5,
        ),
    ):
        gx, gy = node_by_id(data, get_ids[get_key])["pos"]
        data["nodes"].append(
            {
                "id": bridge_id,
                "type": bridge_type,
                "pos": [float(gx) + 240.0, float(gy)],
                "size": [240, 58],
                "flags": {"collapsed": True},
                "order": 90,
                "mode": 0,
                "properties": artsy_props(bridge_type),
                "inputs": [{"name": input_name, "type": "STRING", "link": None}],
                "outputs": [{"name": input_name, "type": "COMBO", "links": []}],
                "title": title,
                "widgets_values": [],
            }
        )
        add_link(data, get_ids[get_key], 0, bridge_id, 0, "STRING")
        add_link(data, bridge_id, 0, SAMPLER_ID, dst_slot, "COMBO")

    save_node = node_by_id(data, CHECKPOINT_SAVE_ID)
    save_node["widgets_values"] = ["checkpoint", ""]
    save_node["widgets_values_named"] = {"key": "checkpoint", "value": ""}
    text_input = next(item for item in save_node["inputs"] if item.get("name") == "text")
    text_slot = save_node["inputs"].index(text_input)
    add_link(data, save_get_id, 0, CHECKPOINT_SAVE_ID, text_slot, "STRING")

    data["last_node_id"] = next_id
    for group in data["groups"]:
        if group["title"] == "Prompts":
            group["bounding"][3] = max(float(group["bounding"][3]), 1680.0)
        if group["title"] == "Sampler":
            group["bounding"][3] = max(float(group["bounding"][3]), 760.0)

    WORKFLOW.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Patched {WORKFLOW.name}: checkpoint cards")


if __name__ == "__main__":
    main()
