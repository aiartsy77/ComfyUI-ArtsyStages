"""Convert ComfyUI UI workflow JSON (v0.4) to /prompt API payloads."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

SKIP_NODE_TYPES = frozenset({"Note"})


def _link_map(links: list[list]) -> dict[int, list]:
    return {row[0]: row for row in links}


def _node_by_id(nodes: list[dict]) -> dict[int, dict]:
    return {int(n["id"]): n for n in nodes}


def strip_optional_reference_images(workflow: dict, *, conditioning_node_id: int = 16) -> dict:
    """Remove LoadImage → H3 conditioning links so text-to-image does not require reference files."""
    graph = copy.deepcopy(workflow)
    nodes = graph.get("nodes") or []
    by_id = _node_by_id(nodes)
    cond = by_id.get(conditioning_node_id)
    if not cond:
        return graph
    drop_ids: set[int] = set()
    for inp in cond.get("inputs") or []:
        name = inp.get("name") or ""
        if not name.startswith("images."):
            continue
        lid = inp.get("link")
        if lid is None:
            continue
        link_row = next((row for row in graph.get("links") or [] if row[0] == lid), None)
        if not link_row:
            inp["link"] = None
            continue
        src_id = int(link_row[1])
        src = by_id.get(src_id)
        if src and src.get("type") == "LoadImage":
            drop_ids.add(src_id)
        inp["link"] = None
    if not drop_ids:
        return graph
    graph["nodes"] = [n for n in nodes if int(n["id"]) not in drop_ids]
    graph["links"] = [
        row
        for row in graph.get("links") or []
        if int(row[1]) not in drop_ids and int(row[3]) not in drop_ids
    ]
    for n in graph["nodes"]:
        for out in n.get("outputs") or []:
            links = out.get("links")
            if links:
                out["links"] = [lid for lid in links if lid in {r[0] for r in graph["links"]}]
    return graph


def patch_widget(workflow: dict, node_id: int, widget: str, value: Any) -> None:
    node = _node_by_id(workflow.get("nodes") or []).get(node_id)
    if not node:
        raise KeyError(f"node id {node_id} not found")
    named = node.setdefault("widgets_values_named", {})
    named[widget] = value


def workflow_to_prompt(workflow: dict) -> dict[str, dict]:
    nodes = workflow.get("nodes") or []
    links = _link_map(workflow.get("links") or [])
    prompt: dict[str, dict] = {}
    for node in nodes:
        type_ = node.get("type")
        if type_ in SKIP_NODE_TYPES:
            continue
        node_id = str(node["id"])
        inputs: dict[str, Any] = {}
        named = node.get("widgets_values_named")
        if isinstance(named, dict):
            for key, val in named.items():
                if key == "resolution_ui":
                    continue
                inputs[key] = val
        for inp in node.get("inputs") or []:
            name = inp.get("name")
            if not name:
                continue
            lid = inp.get("link")
            if lid is not None and lid in links:
                _lid, src_id, src_slot, _dst, _dst_slot, _typ = links[lid]
                inputs[name] = [str(src_id), int(src_slot)]
        prompt[node_id] = {"class_type": type_, "inputs": inputs}
    return prompt


def load_workflow_graph(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def build_api_prompt(
    workflow_path: Path,
    *,
    text_only: bool = True,
    conditioning_node_id: int = 16,
) -> dict[str, dict]:
    graph = load_workflow_graph(workflow_path)
    if text_only:
        graph = strip_optional_reference_images(graph, conditioning_node_id=conditioning_node_id)
    return workflow_to_prompt(graph)


def apply_patches_from_manifest(workflow: dict, manifest: dict, params: dict[str, Any]) -> dict:
    """Patch UI workflow using workflows/.../*.agent.json node map before conversion."""
    graph = copy.deepcopy(workflow)
    nodes_cfg = manifest.get("nodes") or {}
    if "prompt" in params and "prompt" in nodes_cfg:
        n = nodes_cfg["prompt"]
        patch_widget(graph, int(n["id"]), n["widget"], params["prompt"])
    if params.get("seed") is not None and "seed" in nodes_cfg:
        n = nodes_cfg["seed"]
        patch_widget(graph, int(n["id"]), n["widget"], int(params["seed"]))
        patch_widget(graph, int(n["id"]), "control_after_generate", "fixed")
    if params.get("project") is not None and "project" in nodes_cfg:
        n = nodes_cfg["project"]
        patch_widget(graph, int(n["id"]), n["widget"], params["project"])
    res = nodes_cfg.get("resolution") or {}
    res_id = int(res.get("id", 5))
    if params.get("megapixels") is not None:
        patch_widget(graph, res_id, "megapixels", float(params["megapixels"]))
    if params.get("ratio") is not None:
        patch_widget(graph, res_id, "ratio", str(params["ratio"]))
    if params.get("mode") is not None:
        patch_widget(graph, res_id, "mode", str(params["mode"]))
    refs = params.get("reference_images")
    if refs and "reference_images" in nodes_cfg:
        for spec, filename in zip(nodes_cfg["reference_images"], refs, strict=False):
            if not filename:
                continue
            patch_widget(graph, int(spec["id"]), spec.get("widget", "image"), filename)
    return graph