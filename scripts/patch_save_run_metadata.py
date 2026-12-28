"""Wire style_prompt_card into ResolveSaveLabels on sampler_polish_upscale_face_eye.json."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[1] / "workflows" / "sampler_polish_upscale_face_eye.json"

RESOLVE_SAVE_LABELS_ID = 113
NEW_GET_ID = 542
NEW_LINK_ID = 799
GET_POS = [999.417125556592, 2492.668931894323]


def main() -> None:
    data = json.loads(WORKFLOW.read_text(encoding="utf-8"))
    nodes = {node["id"]: node for node in data["nodes"]}

    save_node = nodes[RESOLVE_SAVE_LABELS_ID]
    inputs = save_node.setdefault("inputs", [])
    if not any(item.get("name") == "style_prompt_card" for item in inputs):
        inputs.append(
            {
                "name": "style_prompt_card",
                "shape": 7,
                "type": "STYLE_PROMPT_CARD",
                "link": NEW_LINK_ID,
            }
        )

    if NEW_GET_ID not in nodes:
        data["nodes"].append(
            {
                "id": NEW_GET_ID,
                "type": "GetNode",
                "pos": GET_POS,
                "size": [214, 60],
                "flags": {"collapsed": True},
                "order": 92,
                "mode": 0,
                "properties": {
                    "Node name for S&R": "GetNode",
                    "aux_id": "kijai/ComfyUI-KJNodes",
                    "ue_properties": {
                        "widget_ue_connectable": {},
                        "version": "8.0.1",
                        "input_ue_unconnectable": {},
                    },
                },
                "inputs": [],
                "outputs": [
                    {
                        "name": "STYLE_PROMPT_CARD",
                        "type": "STYLE_PROMPT_CARD",
                        "links": [NEW_LINK_ID],
                    }
                ],
                "title": "Get_style_prompt",
                "widgets_values": ["style_prompt"],
                "widgets_values_named": {"Constant": "style_prompt"},
            }
        )

    links = data["links"]
    if not any(link[0] == NEW_LINK_ID for link in links):
        links.append([NEW_LINK_ID, NEW_GET_ID, 0, RESOLVE_SAVE_LABELS_ID, 16, "STYLE_PROMPT_CARD"])

    data["last_link_id"] = max(int(data.get("last_link_id") or 0), NEW_LINK_ID)
    data["last_node_id"] = max(int(data.get("last_node_id") or 0), NEW_GET_ID)

    WORKFLOW.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Patched {WORKFLOW.name}: Get_style_prompt -> ResolveSaveLabels (link {NEW_LINK_ID})")


if __name__ == "__main__":
    main()