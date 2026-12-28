"""Wire optional LoRA stacks into non-Illustrious upscale backend branches."""

from __future__ import annotations

import json
import sys
from copy import deepcopy
from pathlib import Path

DEFAULT_WORKFLOW = Path(__file__).resolve().parents[1] / "workflows" / "sampler_polish_upscale_face_eye.json"

# KSampler nodes for alternate upscale backends (not Illustrious USDU).
BACKEND_KSAMPLERS = (355, 362, 369, 376, 390, 399, 466, 480, 494)

VER = "0.49.3"
UE = {"widget_ue_connectable": {}, "version": "8.0.1", "input_ue_unconnectable": {}}
GET_LORAS_TITLE = "Get_upscale_backend_loras"
SETTINGS_TITLE = "Upscale Backend LoRAs"
FLUX_DEV_NEG_ENCODE = 374
FLUX_DEV_DUAL_CLIP = 453


def node_by_id(nodes: list[dict], node_id: int) -> dict:
    return next(node for node in nodes if node["id"] == node_id)


def node_by_title(nodes: list[dict], title: str) -> dict | None:
    for node in nodes:
        if node.get("title") == title:
            return node
    return None


def input_slot(node: dict, name: str) -> int:
    for index, inp in enumerate(node.get("inputs") or []):
        if inp.get("name") == name:
            return index
    raise KeyError(f"Node {node.get('id')} has no input {name!r}")


def link_record(links: list[list], link_id: int) -> list:
    return next(link for link in links if link[0] == link_id)


def follow_input(links: list[list], node_by: dict[int, dict], node_id: int, input_name: str) -> tuple[int, int, int] | None:
    node = node_by[node_id]
    slot = input_slot(node, input_name)
    link_id = node["inputs"][slot].get("link")
    if link_id is None:
        return None
    record = link_record(links, link_id)
    return link_id, record[1], record[2]


def props(name: str, *, cnr: str = "comfy-core") -> dict:
    return {
        "cnr_id": cnr,
        "ver": VER,
        "Node name for S&R": name,
        "ue_properties": deepcopy(UE),
    }


def next_node_id(data: dict) -> int:
    data["last_node_id"] = int(data["last_node_id"]) + 1
    return int(data["last_node_id"])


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


def drop_link(data: dict, link_id: int) -> None:
    data["links"] = [link for link in data["links"] if link[0] != link_id]
    for node in data["nodes"]:
        for output in node.get("outputs") or []:
            if output.get("links"):
                output["links"] = [lid for lid in output["links"] if lid != link_id]
        for inp in node.get("inputs") or []:
            if inp.get("link") == link_id:
                inp["link"] = None


def clip_targets_for_ksampler(links: list[list], node_by: dict[int, dict], ksampler_id: int) -> tuple[tuple[int, int], list[tuple[int, int, int]]]:
    clip_src: tuple[int, int] | None = None
    targets: list[tuple[int, int, int]] = []
    ks = node_by[ksampler_id]
    for cond_name in ("positive", "negative"):
        slot = input_slot(ks, cond_name)
        link_id = ks["inputs"][slot].get("link")
        if link_id is None:
            continue
        cond_node_id = link_record(links, link_id)[1]
        cond_node = node_by[cond_node_id]
        if cond_node["type"] == "CLIPTextEncode":
            clip_follow = follow_input(links, node_by, cond_node_id, "clip")
            if not clip_follow:
                continue
            clip_link_id, src_id, src_slot = clip_follow
            dst_slot = input_slot(cond_node, "clip")
            targets.append((cond_node_id, dst_slot, clip_link_id))
            if clip_src is None:
                clip_src = (src_id, src_slot)
            elif clip_src != (src_id, src_slot):
                raise SystemExit(
                    f"KSampler {ksampler_id}: mismatched CLIP sources {clip_src} vs {(src_id, src_slot)} "
                    "(expected a single shared CLIP per backend branch)"
                )
        elif cond_node["type"] == "MiniMaxH3ImageConditioning":
            clip_follow = follow_input(links, node_by, cond_node_id, "clip")
            if not clip_follow:
                continue
            clip_link_id, src_id, src_slot = clip_follow
            dst_slot = input_slot(cond_node, "clip")
            targets.append((cond_node_id, dst_slot, clip_link_id))
            if clip_src is None:
                clip_src = (src_id, src_slot)
    if clip_src is None:
        raise SystemExit(f"KSampler {ksampler_id}: no CLIP consumers found")
    return clip_src, targets


def model_hook_for_ksampler(
    links: list[list],
    node_by: dict[int, dict],
    ksampler_id: int,
) -> tuple[int, int, int, int, int]:
    """Return link to drop, model_src, model_src_slot, model_dst_id, model_dst_slot."""
    model_follow = follow_input(links, node_by, ksampler_id, "model")
    if not model_follow:
        raise SystemExit(f"KSampler {ksampler_id}: model input not linked")
    link_id, src_id, src_slot = model_follow
    src_node = node_by[src_id]
    if src_node["type"] == "MiniMaxH3SigmaShift":
        sigma_follow = follow_input(links, node_by, src_id, "model")
        if not sigma_follow:
            raise SystemExit(f"Sigma shift {src_id}: model input not linked")
        sigma_link_id, unet_id, unet_slot = sigma_follow
        return sigma_link_id, unet_id, unet_slot, src_id, input_slot(src_node, "model")
    ks_slot = input_slot(node_by[ksampler_id], "model")
    return link_id, src_id, src_slot, ksampler_id, ks_slot


def apply_lora_title_for_ksampler(ksampler_id: int) -> str:
    return f"Backend Upscale LoRAs ({ksampler_id})"


def fix_flux_dev_negative_clip(data: dict) -> None:
    """Route Flux Dev negative encode through DualCLIPLoader like the positive encode."""
    node_by = {n["id"]: n for n in data["nodes"]}
    neg = node_by.get(FLUX_DEV_NEG_ENCODE)
    dual = node_by.get(FLUX_DEV_DUAL_CLIP)
    if not neg or not dual or neg.get("type") != "CLIPTextEncode":
        return
    clip_slot = input_slot(neg, "clip")
    old_link = neg["inputs"][clip_slot].get("link")
    if old_link is None:
        return
    record = link_record(data["links"], old_link)
    if record[1] == FLUX_DEV_DUAL_CLIP and record[2] == 0:
        return
    drop_link(data, old_link)
    add_link(data, FLUX_DEV_DUAL_CLIP, 0, FLUX_DEV_NEG_ENCODE, clip_slot, "CLIP")


def patch_workflow(path: Path) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    nodes: list[dict] = data["nodes"]
    node_by = {n["id"]: n for n in nodes}
    links: list[list] = data["links"]

    fix_flux_dev_negative_clip(data)
    nodes = data["nodes"]
    node_by = {n["id"]: n for n in nodes}
    links = data["links"]

    if node_by_title(nodes, GET_LORAS_TITLE):
        print(f"Already patched ({GET_LORAS_TITLE} present); skipping {path}")
        return

    missing = [kid for kid in BACKEND_KSAMPLERS if kid not in node_by]
    if missing:
        raise SystemExit(f"Missing expected KSampler node ids: {missing}")

    settings_id = next_node_id(data)
    set_loras_id = next_node_id(data)
    get_loras_id = next_node_id(data)
    node_by = {n["id"]: n for n in nodes}

    nodes.extend(
        [
            {
                "id": settings_id,
                "type": "ArtsyStages_UpscaleBackendLoras",
                "pos": [920, 380],
                "size": [400, 340],
                "flags": {},
                "order": 0,
                "mode": 0,
                "properties": {"Node name for S&R": "ArtsyStages_UpscaleBackendLoras", "ue_properties": deepcopy(UE)},
                "inputs": [],
                "outputs": [
                    {"name": "loras", "type": "LORA_STACK", "slot_index": 0, "links": []},
                    {"name": "summary", "type": "STRING", "slot_index": 1, "links": []},
                ],
                "title": SETTINGS_TITLE,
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
            },
            {
                "id": set_loras_id,
                "type": "SetNode",
                "pos": [4088, 1120],
                "size": [250, 60],
                "flags": {"collapsed": True},
                "order": 0,
                "mode": 0,
                "properties": {
                    "Node name for S&R": "SetNode",
                    "aux_id": "kijai/ComfyUI-KJNodes",
                    "previousName": "upscale_backend_loras",
                    "ue_properties": deepcopy(UE),
                },
                "inputs": [{"name": "LORA_STACK", "type": "LORA_STACK", "link": None}],
                "outputs": [{"name": "*", "type": "*", "links": None}],
                "title": "Set_upscale_backend_loras",
                "widgets_values": ["upscale_backend_loras"],
                "widgets_values_named": {"Constant": "upscale_backend_loras"},
            },
            {
                "id": get_loras_id,
                "type": "GetNode",
                "pos": [6880, 1780],
                "size": [260, 60],
                "flags": {"collapsed": True},
                "order": 0,
                "mode": 0,
                "properties": {
                    "Node name for S&R": "GetNode",
                    "aux_id": "kijai/ComfyUI-KJNodes",
                    "ue_properties": deepcopy(UE),
                },
                "inputs": [],
                "outputs": [{"name": "LORA_STACK", "type": "LORA_STACK", "links": []}],
                "title": GET_LORAS_TITLE,
                "widgets_values": ["upscale_backend_loras"],
                "widgets_values_named": {"Constant": "upscale_backend_loras"},
                "color": "#432",
                "bgcolor": "#653",
            },
        ]
    )
    node_by = {n["id"]: n for n in nodes}

    stack_link = add_link(data, settings_id, 0, set_loras_id, 0, "LORA_STACK")

    apply_node_ids: list[int] = []
    for ksampler_id in BACKEND_KSAMPLERS:
        ks = node_by[ksampler_id]
        drop_model_link, model_src, model_src_slot, model_dst, model_dst_slot = model_hook_for_ksampler(
            links, node_by, ksampler_id
        )
        clip_src, clip_targets = clip_targets_for_ksampler(links, node_by, ksampler_id)
        clip_src_id, clip_src_slot = clip_src

        apply_id = next_node_id(data)
        node_by = {n["id"]: n for n in nodes}
        nodes.append(
            {
                "id": apply_id,
                "type": "ArtsyStages_ApplyLoraStack",
                "pos": [float(ks["pos"][0]) - 520, float(ks["pos"][1])],
                "size": [320, 262],
                "flags": {},
                "order": 0,
                "mode": ks.get("mode", 0),
                "properties": {"Node name for S&R": "ArtsyStages_ApplyLoraStack", "ue_properties": deepcopy(UE)},
                "inputs": [
                    {"name": "model", "type": "MODEL", "link": None},
                    {"name": "clip", "type": "CLIP", "link": None},
                    {"name": "loras", "type": "LORA_STACK", "link": None},
                ],
                "outputs": [
                    {"name": "model", "type": "MODEL", "slot_index": 0, "links": []},
                    {"name": "clip", "type": "CLIP", "slot_index": 1, "links": []},
                    {"name": "applied", "type": "STRING", "slot_index": 2, "links": []},
                    {"name": "missing", "type": "STRING", "slot_index": 3, "links": []},
                ],
                "title": apply_lora_title_for_ksampler(ksampler_id),
                "widgets_values": ["upscale", True, -1, -1],
                "widgets_values_named": {
                    "stage": "upscale",
                    "enabled": True,
                    "character_weight": -1,
                    "clothing_weight": -1,
                },
            }
        )
        apply_node_ids.append(apply_id)

        drop_link(data, drop_model_link)
        links = data["links"]
        node_by = {n["id"]: n for n in nodes}

        add_link(data, model_src, model_src_slot, apply_id, 0, "MODEL")
        add_link(data, clip_src_id, clip_src_slot, apply_id, 1, "CLIP")
        add_link(data, get_loras_id, 0, apply_id, 2, "LORA_STACK")
        add_link(data, apply_id, 0, model_dst, model_dst_slot, "MODEL")

        for dst_id, dst_slot, old_clip_link in clip_targets:
            drop_link(data, old_clip_link)
            links = data["links"]
            add_link(data, apply_id, 1, dst_id, dst_slot, "CLIP")

    get_node = node_by_id(nodes, get_loras_id)
    get_out = get_node["outputs"][0]
    get_out["links"] = [
        lid
        for lid in (
            link[0]
            for link in data["links"]
            if link[1] == get_loras_id and link[2] == 0
        )
    ]

    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"Updated {path} (settings={settings_id}, get={get_loras_id}, apply nodes={apply_node_ids}, set link={stack_link})")


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_WORKFLOW
    patch_workflow(path)


if __name__ == "__main__":
    main()