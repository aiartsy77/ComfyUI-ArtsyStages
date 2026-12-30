"""Wire NL character prompt assemble loras output and style LoRA input in Krea 2 workflow."""

from __future__ import annotations

import json
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[1] / "workflows" / "image" / "generate" / "gen_krea_2_cards_face_upscale.json"
ASSEMBLE_TYPE = "ArtsyStages_AssembleNaturalLanguageCharacterPrompt"
STYLE_LORAS_TYPE = "ArtsyStages_SelectKrea2StyleLoras"
APPLY_LORAS_TYPE = "ArtsyStages_ApplyLoraStack"


def node_by_id(data: dict, node_id: int) -> dict:
    return next(node for node in data["nodes"] if node["id"] == node_id)


def node_by_type(data: dict, node_type: str) -> dict:
    return next(node for node in data["nodes"] if node.get("type") == node_type)


def find_link(data: dict, link_id: int) -> list:
    for link in data["links"]:
        if link[0] == link_id:
            return link
    raise KeyError(link_id)


def remove_link(data: dict, link_id: int) -> None:
    link = find_link(data, link_id)
    _, src, src_slot, dst, dst_slot, _typ = link
    src_node = node_by_id(data, src)
    out_links = src_node["outputs"][src_slot].get("links") or []
    if link_id in out_links:
        out_links.remove(link_id)
    dst_node = node_by_id(data, dst)
    if dst_slot < len(dst_node.get("inputs") or []):
        inp = dst_node["inputs"][dst_slot]
        if inp.get("link") == link_id:
            del inp["link"]
    data["links"] = [item for item in data["links"] if item[0] != link_id]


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
    while len(dst_node.get("inputs") or []) <= dst_slot:
        dst_node.setdefault("inputs", []).append({"name": "", "type": ""})
    dst_node["inputs"][dst_slot]["link"] = link_id
    return link_id


def input_slot(node: dict, name: str) -> int:
    for index, inp in enumerate(node.get("inputs") or []):
        if inp.get("name") == name:
            return index
    raise KeyError(name)


def output_slot(node: dict, name: str) -> int:
    for index, out in enumerate(node.get("outputs") or []):
        if out.get("name") == name:
            return index
    raise KeyError(name)


def ensure_assemble_io(assemble: dict) -> None:
    outputs = assemble.setdefault("outputs", [])
    names = {out.get("name") for out in outputs}
    if "loras" not in names:
        outputs.append({"name": "loras", "type": "LORA_STACK", "links": []})
    inputs = assemble.setdefault("inputs", [])
    by_name = {inp.get("name"): inp for inp in inputs}
    order = [
        "base_prompt_card",
        "character_yaml",
        "pose",
        "perspective",
        "expression",
        "clothing",
        "location_card",
        "location",
        "style_loras",
        "style_prompt_card",
        "style_prompt_override",
        "extra",
    ]
    type_by_name = {
        "base_prompt_card": "BASE_PROMPT_CARD",
        "character_yaml": "STRING",
        "pose": "STRING",
        "perspective": "STRING",
        "expression": "STRING",
        "clothing": "CLOTHING_CARD",
        "location_card": "LOCATION_CARD",
        "location": "STRING",
        "style_loras": "LORA_STACK",
        "style_prompt_card": "STYLE_PROMPT_CARD",
        "style_prompt_override": "STRING",
        "extra": "STRING",
    }
    optional_shape = {
        "clothing",
        "location_card",
        "location",
        "style_loras",
        "style_prompt_card",
        "style_prompt_override",
        "extra",
    }
    rebuilt: list[dict] = []
    for name in order:
        entry = by_name.get(name, {"name": name, "type": type_by_name[name]})
        entry["name"] = name
        entry["type"] = type_by_name[name]
        if name in optional_shape:
            entry["shape"] = 7
        rebuilt.append(entry)
    assemble["inputs"] = rebuilt


def fix_link_dst_slots(data: dict, node_id: int, assemble: dict) -> None:
    slot_by_link: dict[int, int] = {}
    for index, inp in enumerate(assemble.get("inputs") or []):
        link_id = inp.get("link")
        if link_id is not None:
            slot_by_link[int(link_id)] = index
    for link in data["links"]:
        if link[3] != node_id:
            continue
        link_id = link[0]
        if link_id in slot_by_link:
            link[4] = slot_by_link[link_id]


def main() -> None:
    data = json.loads(WORKFLOW.read_text(encoding="utf-8"))
    assemble = node_by_type(data, ASSEMBLE_TYPE)
    style_loras = node_by_type(data, STYLE_LORAS_TYPE)
    apply_loras = node_by_type(data, APPLY_LORAS_TYPE)
    ensure_assemble_io(assemble)
    fix_link_dst_slots(data, assemble["id"], assemble)

    # Reroute direct style LoRAs -> Apply LoRA Stack through assemble output.
    style_to_apply: list[int] = []
    for link in data["links"]:
        link_id, src, src_slot, dst, dst_slot, typ = link
        if src == style_loras["id"] and dst == apply_loras["id"] and typ == "LORA_STACK":
            style_to_apply.append(link_id)
    for link_id in style_to_apply:
        remove_link(data, link_id)

    style_slot = input_slot(assemble, "style_loras")
    add_link(data, style_loras["id"], output_slot(style_loras, "loras"), assemble["id"], style_slot, "LORA_STACK")

    apply_slot = input_slot(apply_loras, "loras")
    existing_apply = [
        link[0]
        for link in data["links"]
        if link[1] == assemble["id"] and link[3] == apply_loras["id"] and link[5] == "LORA_STACK"
    ]
    for link_id in existing_apply:
        remove_link(data, link_id)
    add_link(
        data,
        assemble["id"],
        output_slot(assemble, "loras"),
        apply_loras["id"],
        apply_slot,
        "LORA_STACK",
    )
    fix_link_dst_slots(data, assemble["id"], assemble)

    WORKFLOW.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"Updated {WORKFLOW.name}: style LoRAs -> assemble -> Apply LoRA Stack")


if __name__ == "__main__":
    main()