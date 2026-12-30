"""Add Prompt assembly group, Krea 2 prompt cards, and style LoRA stack to the Krea 2 workflow."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[1] / "workflows" / "image" / "generate" / "gen_krea_2_cards_face_upscale.json"
DEFAULT_BASE_CARD = "FEMALE_IMAGE.yaml"
DEFAULT_STYLE_PROMPT = "pixar3d.yaml"
UE = {"widget_ue_connectable": {}, "version": "8.0.1", "input_ue_unconnectable": {}}
CKPT_LOADER_ID = 23
KSAMPLER_ID = 32
ENC_POS_ID = 29
ENC_NEG_ID = 30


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


def find_link(data: dict, link_id: int) -> list:
    for link in data["links"]:
        if link[0] == link_id:
            return link
    raise KeyError(link_id)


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


def remove_link_from_output(data: dict, link_id: int) -> None:
    for node in data["nodes"]:
        for output in node.get("outputs") or []:
            links = output.get("links")
            if isinstance(links, list) and link_id in links:
                links.remove(link_id)


def main() -> None:
    data = json.loads(WORKFLOW.read_text(encoding="utf-8"))
    if any(node.get("type") == "ArtsyStages_AssembleSimplePromptParts" for node in data["nodes"]):
        print("Krea workflow already has prompt assembly nodes")
        return

    scene_node = node_by_id(data, 1)
    scene_node["title"] = "Scene detail"
    set_prompt = node_by_id(data, 12)
    ckpt = node_by_id(data, CKPT_LOADER_ID)

    last_nid = int(data.get("last_node_id") or 0)
    base_card_id = last_nid + 1
    style_prompt_id = last_nid + 2
    assemble_id = last_nid + 3
    fill_id = last_nid + 4
    style_loras_id = last_nid + 5
    apply_loras_id = last_nid + 6
    data["last_node_id"] = apply_loras_id

    data["nodes"].extend(
        [
            {
                "id": base_card_id,
                "type": "ArtsyStages_LoadKrea2BasePromptCard",
                "pos": [80, -1180],
                "size": [340, 82],
                "flags": {},
                "order": 200,
                "mode": 0,
                "properties": artsy_props("ArtsyStages_LoadKrea2BasePromptCard"),
                "inputs": [],
                "outputs": [{"name": "card", "type": "BASE_PROMPT_CARD", "links": []}],
                "title": "Base prompt card",
                "widgets_values": [DEFAULT_BASE_CARD],
            },
            {
                "id": style_prompt_id,
                "type": "ArtsyStages_LoadKrea2StylePromptCard",
                "pos": [80, -1060],
                "size": [340, 82],
                "flags": {},
                "order": 201,
                "mode": 0,
                "properties": artsy_props("ArtsyStages_LoadKrea2StylePromptCard"),
                "inputs": [],
                "outputs": [{"name": "card", "type": "STYLE_PROMPT_CARD", "links": []}],
                "title": "Style prompt card",
                "widgets_values": [DEFAULT_STYLE_PROMPT],
            },
            {
                "id": assemble_id,
                "type": "ArtsyStages_AssembleSimplePromptParts",
                "pos": [460, -1100],
                "size": [320, 120],
                "flags": {},
                "order": 202,
                "mode": 0,
                "properties": artsy_props("ArtsyStages_AssembleSimplePromptParts"),
                "inputs": [
                    {"name": "style_prompt_card", "type": "STYLE_PROMPT_CARD", "link": None},
                    {"name": "extra", "type": "STRING", "widget": {"name": "extra"}, "link": None},
                ],
                "outputs": [
                    {"name": "parts", "type": "PROMPT_PARTS", "links": []},
                    {"name": "preview", "type": "STRING", "links": []},
                ],
                "widgets_values": [""],
                "widgets_values_named": {"extra": ""},
            },
            {
                "id": fill_id,
                "type": "ArtsyStages_FillBasePrompt",
                "pos": [820, -1100],
                "size": [320, 98],
                "flags": {},
                "order": 203,
                "mode": 0,
                "properties": artsy_props("ArtsyStages_FillBasePrompt"),
                "inputs": [
                    {"name": "card", "type": "BASE_PROMPT_CARD", "link": None},
                    {"name": "parts", "type": "PROMPT_PARTS", "link": None},
                ],
                "outputs": [
                    {"name": "prompt", "type": "STRING", "links": []},
                    {"name": "template", "type": "STRING", "links": []},
                    {"name": "missing", "type": "STRING", "links": []},
                    {"name": "parts", "type": "PROMPT_PARTS", "links": []},
                ],
            },
            {
                "id": style_loras_id,
                "type": "ArtsyStages_SelectKrea2StyleLoras",
                "pos": [2520, -1180],
                "size": [340, 120],
                "flags": {},
                "order": 204,
                "mode": 0,
                "properties": artsy_props("ArtsyStages_SelectKrea2StyleLoras"),
                "inputs": [],
                "outputs": [
                    {"name": "selection", "type": "STYLE_SELECTION", "links": []},
                    {"name": "loras", "type": "LORA_STACK", "links": []},
                    {"name": "summary", "type": "STRING", "links": []},
                ],
                "widgets_values": ["[]"],
            },
            {
                "id": apply_loras_id,
                "type": "ArtsyStages_ApplyLoraStack",
                "pos": [2880, -1120],
                "size": [320, 130],
                "flags": {},
                "order": 205,
                "mode": 0,
                "properties": artsy_props("ArtsyStages_ApplyLoraStack"),
                "inputs": [
                    {"name": "model", "type": "MODEL", "link": None},
                    {"name": "clip", "type": "CLIP", "link": None},
                    {"name": "loras", "type": "LORA_STACK", "link": None},
                ],
                "outputs": [
                    {"name": "model", "type": "MODEL", "links": []},
                    {"name": "clip", "type": "CLIP", "links": []},
                    {"name": "applied", "type": "STRING", "links": []},
                    {"name": "missing", "type": "STRING", "links": []},
                ],
                "widgets_values": ["image", True],
                "widgets_values_named": {"stage": "image", "enabled": True},
            },
        ]
    )

    # Prompt chain: scene -> assemble -> fill -> Set_sampler_prompt
    scene_node["outputs"][0]["links"] = []
    remove_link_from_output(data, 1)
    data["links"] = [link for link in data["links"] if link[0] != 1]
    set_prompt["inputs"][0]["link"] = None

    link_style_card = add_link(data, style_prompt_id, 0, assemble_id, 0, "STYLE_PROMPT_CARD")
    link_scene = add_link(data, 1, 0, assemble_id, 1, "STRING")
    link_base = add_link(data, base_card_id, 0, fill_id, 0, "BASE_PROMPT_CARD")
    link_parts = add_link(data, assemble_id, 0, fill_id, 1, "PROMPT_PARTS")
    link_prompt = add_link(data, fill_id, 0, 12, 0, "STRING")

    # LoRA stack between checkpoint loader and sampler / encoders
    for old_link_id in (14, 16, 17, 27, 28):
        try:
            old = find_link(data, old_link_id)
        except KeyError:
            continue
        remove_link_from_output(data, old_link_id)
        dst_node = node_by_id(data, old[3])
        if dst_node["inputs"][old[4]].get("link") == old_link_id:
            dst_node["inputs"][old[4]]["link"] = None
    data["links"] = [link for link in data["links"] if link[0] not in {14, 16, 17, 27, 28}]

    ckpt["outputs"][0]["links"] = [lid for lid in ckpt["outputs"][0].get("links") or [] if lid not in {14, 27}]
    ckpt["outputs"][1]["links"] = [lid for lid in ckpt["outputs"][1].get("links") or [] if lid not in {16, 17, 28}]

    add_link(data, CKPT_LOADER_ID, 0, apply_loras_id, 0, "MODEL")
    add_link(data, CKPT_LOADER_ID, 1, apply_loras_id, 1, "CLIP")
    add_link(data, style_loras_id, 1, apply_loras_id, 2, "LORA_STACK")
    add_link(data, apply_loras_id, 0, KSAMPLER_ID, 0, "MODEL")
    add_link(data, apply_loras_id, 1, ENC_POS_ID, 1, "CLIP")
    add_link(data, apply_loras_id, 1, ENC_NEG_ID, 1, "CLIP")
    face_detailer = next(
        (node for node in data["nodes"] if node.get("type") == "FaceDetailer" or "FaceDetailer" in str(node.get("type"))),
        None,
    )
    if face_detailer is not None:
        model_in = next((idx for idx, inp in enumerate(face_detailer["inputs"]) if inp.get("name") == "model"), None)
        clip_in = next((idx for idx, inp in enumerate(face_detailer["inputs"]) if inp.get("name") == "clip"), None)
        if model_in is not None:
            add_link(data, apply_loras_id, 0, face_detailer["id"], model_in, "MODEL")
        if clip_in is not None:
            add_link(data, apply_loras_id, 1, face_detailer["id"], clip_in, "CLIP")

    # Checkpoint card widget path (folder layout change)
    for node in data["nodes"]:
        if node.get("type") != "ArtsyStages_SelectCheckpointCard":
            continue
        widgets = node.get("widgets_values") or []
        named = node.get("widgets_values_named") or {}
        card = str(named.get("card") or (widgets[1] if len(widgets) > 1 else ""))
        if card.startswith("krea2/"):
            card = card.split("/", 1)[1]
            if len(widgets) > 1:
                widgets[1] = card
            named["card"] = card
            node["widgets_values_named"] = named

    next_group_id = max((group.get("id") or 0 for group in data.get("groups") or []), default=0) + 1
    data.setdefault("groups", []).append(
        {
            "id": next_group_id,
            "title": "Prompt assembly",
            "bounding": [40, -1280, 1180, 520],
            "color": "#3f789e",
            "flags": {},
        }
    )

    WORKFLOW.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(
        f"Patched {WORKFLOW.name}: prompt assembly (links {link_style_card}, {link_scene}, "
        f"{link_base}, {link_parts}, {link_prompt})"
    )


if __name__ == "__main__":
    main()