"""Face-detailer defaults for clean Krea 2 skin: negative prompt, euler, lower denoise."""

from __future__ import annotations

import json
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[1] / "workflows" / "image" / "generate" / "gen_krea_2_cards_face_upscale.json"
FACE_DETAILER_ID = 49
FACE_NEG_ENCODE_ID = 48
SAMPLER_NAME_LINK = 137
SCHEDULER_LINK = 140
MARKER_TITLE = "Set_face_negative"
FACE_NEGATIVE_TEXT = (
    "freckles, moles, blemishes, acne, pimples, spots, skin pores, rough skin, textured skin, "
    "wrinkles, scars, oily skin, indentations, "
    "blurry face, distorted features, extra eyes, watermark, text"
)


def node_by_id(data: dict, node_id: int) -> dict:
    return next(node for node in data["nodes"] if node["id"] == node_id)


def node_by_title(data: dict, title: str) -> dict | None:
    for node in data["nodes"]:
        if node.get("title") == title:
            return node
    return None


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


def facedetailer_named(face: dict) -> dict:
    named = face.get("widgets_values_named")
    if isinstance(named, dict):
        return named
    named = {}
    face["widgets_values_named"] = named
    return named


def tune_facedetailer_widgets(face: dict) -> None:
    named = facedetailer_named(face)
    named["guide_size"] = 768
    named["max_size"] = 768
    named["sampler_name"] = "euler"
    named["scheduler"] = "normal"
    named["denoise"] = 0.12
    named["force_inpaint"] = False
    widgets = face.get("widgets_values")
    if isinstance(widgets, list) and len(widgets) >= 13:
        widgets[0] = 768
        widgets[2] = 768
        widgets[7] = "euler"
        widgets[8] = "normal"
        widgets[9] = 0.12
        widgets[12] = False


def ensure_face_negative_encode_text_input(encode: dict) -> int:
    for index, inp in enumerate(encode.get("inputs", [])):
        if inp.get("name") == "text":
            return index
    clip_index = next(i for i, inp in enumerate(encode["inputs"]) if inp.get("name") == "clip")
    encode["inputs"].insert(
        clip_index,
        {"name": "text", "type": "STRING", "widget": {"name": "text"}, "link": None},
    )
    return clip_index


def main() -> None:
    data = json.loads(WORKFLOW.read_text(encoding="utf-8"))
    if node_by_title(data, MARKER_TITLE) is not None:
        print(f"{WORKFLOW.name}: face skin tune already applied ({MARKER_TITLE} present)")
        return

    face_pos = node_by_title(data, "Face Positive")
    set_face_prompt = node_by_title(data, "Set_face_prompt")
    if face_pos is None or set_face_prompt is None:
        raise RuntimeError("Expected Face Positive and Set_face_prompt in workflow")

    next_id = int(data.get("last_node_id") or 0) + 1
    face_neg_id = next_id
    next_id += 1
    set_face_neg_id = next_id
    next_id += 1
    get_face_neg_id = next_id

    fx, fy = face_pos["pos"]
    data["nodes"].append(
        {
            "id": face_neg_id,
            "type": "PrimitiveStringMultiline",
            "pos": [float(fx), float(fy) + 180.0],
            "size": [340, 140],
            "flags": {},
            "order": 2,
            "mode": face_pos.get("mode", 0),
            "properties": {
                "cnr_id": "comfy-core",
                "ver": "0.49.3",
                "Node name for S&R": "PrimitiveStringMultiline",
            },
            "inputs": [],
            "outputs": [{"name": "STRING", "type": "STRING", "links": []}],
            "title": "Face Negative",
            "widgets_values": [FACE_NEGATIVE_TEXT],
            "widgets_values_named": {"value": FACE_NEGATIVE_TEXT},
            "color": "#2a363b",
            "bgcolor": "#3f5159",
        }
    )

    sx, sy = set_face_prompt["pos"]
    data["nodes"].append(
        {
            "id": set_face_neg_id,
            "type": "SetNode",
            "pos": [float(sx), float(sy) + 120.0],
            "size": [214, 60],
            "flags": {"collapsed": True},
            "order": set_face_prompt.get("order", 52) + 1,
            "mode": set_face_prompt.get("mode", 0),
            "properties": {
                "Node name for S&R": "SetNode",
                "aux_id": "kijai/ComfyUI-KJNodes",
                "previousName": "face_negative",
            },
            "inputs": [{"name": "STRING", "type": "STRING", "link": None}],
            "outputs": [{"name": "*", "type": "*", "links": None}],
            "title": MARKER_TITLE,
            "widgets_values": ["face_negative"],
            "widgets_values_named": {"Constant": "face_negative"},
        }
    )

    get_face_prompt_face = next(
        (
            node
            for node in data["nodes"]
            if node.get("title") == "Get_face_prompt"
            and node.get("type") == "GetNode"
            and node.get("id") == 43
        ),
        node_by_id(data, 43),
    )
    gx, gy = get_face_prompt_face["pos"]
    data["nodes"].append(
        {
            "id": get_face_neg_id,
            "type": "GetNode",
            "pos": [float(gx), float(gy) + 56.0],
            "size": [214, 60],
            "flags": {"collapsed": True},
            "order": get_face_prompt_face.get("order", 16) + 1,
            "mode": 0,
            "properties": {
                "Node name for S&R": "GetNode",
                "aux_id": "kijai/ComfyUI-KJNodes",
            },
            "inputs": [],
            "outputs": [{"name": "STRING", "type": "STRING", "links": []}],
            "title": "Get_face_negative",
            "widgets_values": ["face_negative"],
            "widgets_values_named": {"Constant": "face_negative"},
        }
    )

    add_link(data, face_neg_id, 0, set_face_neg_id, 0, "STRING")
    encode = node_by_id(data, FACE_NEG_ENCODE_ID)
    text_slot = ensure_face_negative_encode_text_input(encode)
    add_link(data, get_face_neg_id, 0, FACE_NEG_ENCODE_ID, text_slot, "STRING")

    face = node_by_id(data, FACE_DETAILER_ID)
    for link_id in (SAMPLER_NAME_LINK, SCHEDULER_LINK):
        remove_link(data, link_id)
    for inp in face.get("inputs", []):
        if inp.get("name") in ("sampler_name", "scheduler"):
            inp["link"] = None
    tune_facedetailer_widgets(face)

    data["last_node_id"] = get_face_neg_id
    WORKFLOW.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Patched {WORKFLOW.name}: face negative bus + gentler FaceDetailer settings")


if __name__ == "__main__":
    main()