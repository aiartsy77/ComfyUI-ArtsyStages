"""Convert ComfyUI UI workflow JSON (v0.4) to /prompt API payloads."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

SKIP_NODE_TYPES = frozenset({"Note"})
KJ_BUS_NODE_TYPES = frozenset({"SetNode", "GetNode"})
API_SKIP_NODE_TYPES = frozenset({"ShowText|pysssss"})


def _link_map(links: list[list]) -> dict[int, list]:
    return {row[0]: row for row in links}


def _node_by_id(nodes: list[dict]) -> dict[int, dict]:
    return {int(n["id"]): n for n in nodes}


def _load_image_filename(node: dict) -> str:
    named = node.get("widgets_values_named") or {}
    if isinstance(named.get("image"), str):
        return named["image"].strip()
    values = node.get("widgets_values") or []
    if values and isinstance(values[0], str):
        return values[0].strip()
    return ""


def _bus_load_image_sources(workflow: dict) -> dict[str, int]:
    """Map KJ bus Constant name → LoadImage node id."""
    by_id = _node_by_id(workflow.get("nodes") or [])
    links = _link_map(workflow.get("links") or [])
    out: dict[str, int] = {}
    for node in workflow.get("nodes") or []:
        if node.get("type") != "SetNode":
            continue
        constant = (node.get("widgets_values_named") or {}).get("Constant")
        if not isinstance(constant, str):
            continue
        for inp in node.get("inputs") or []:
            lid = inp.get("link")
            if lid is None or lid not in links:
                continue
            src_id = int(links[lid][1])
            src = by_id.get(src_id)
            if src and src.get("type") == "LoadImage":
                out[constant] = src_id
    return out


def _resolve_conditioning_image_source(
    workflow: dict,
    link_id: int,
    *,
    by_id: dict[int, dict],
    links: dict[int, list],
    bus_sources: dict[str, int],
) -> int | None:
    if link_id not in links:
        return None
    src_id = int(links[link_id][1])
    src = by_id.get(src_id)
    if not src:
        return None
    if src.get("type") == "LoadImage":
        return src_id
    if src.get("type") == "GetNode":
        constant = (src.get("widgets_values_named") or {}).get("Constant")
        if isinstance(constant, str):
            return bus_sources.get(constant)
    return None


def strip_optional_reference_images(workflow: dict, *, conditioning_node_id: int = 16) -> dict:
    """Disconnect optional reference pictures (incl. KJ Get/Set) for text-only API runs."""
    graph = copy.deepcopy(workflow)
    nodes = graph.get("nodes") or []
    by_id = _node_by_id(nodes)
    cond = by_id.get(conditioning_node_id)
    if not cond:
        return graph
    links = _link_map(graph.get("links") or [])
    bus_sources = _bus_load_image_sources(graph)
    drop_ids: set[int] = set()
    for inp in cond.get("inputs") or []:
        name = inp.get("name") or ""
        if not name.startswith("images."):
            continue
        lid = inp.get("link")
        if lid is None:
            continue
        load_id = _resolve_conditioning_image_source(
            graph, lid, by_id=by_id, links=links, bus_sources=bus_sources
        )
        if load_id is not None and not _load_image_filename(by_id[load_id]):
            drop_ids.add(load_id)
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
            out_links = out.get("links")
            if out_links:
                valid = {r[0] for r in graph["links"]}
                out["links"] = [lid for lid in out_links if lid in valid]
    return graph


def prepare_headless_api(workflow: dict, manifest: dict) -> dict:
    """Review pass-through and other flags so /prompt runs without UI pause."""
    graph = copy.deepcopy(workflow)
    review = (manifest.get("nodes") or {}).get("review")
    if not review:
        return graph
    for key, val in (review.get("widgets") or {}).items():
        patch_widget(graph, int(review["id"]), key, val)
    return graph


def drop_empty_load_images(prompt: dict[str, dict]) -> dict[str, dict]:
    drop: set[str] = set()
    for node_id, spec in prompt.items():
        if spec.get("class_type") != "LoadImage":
            continue
        img = (spec.get("inputs") or {}).get("image", "")
        if not str(img).strip():
            drop.add(node_id)

    def resolve(ref: Any) -> Any:
        if isinstance(ref, list) and len(ref) == 2 and str(ref[0]) in drop:
            return None
        return ref

    out: dict[str, dict] = {}
    for node_id, spec in prompt.items():
        if node_id in drop:
            continue
        inputs = {k: v for k, v in ((spec.get("inputs") or {}).items()) if resolve(v) is not None}
        cleaned = {k: resolve(v) for k, v in inputs.items()}
        out[node_id] = {"class_type": spec["class_type"], "inputs": cleaned}
    return out


def patch_widget(workflow: dict, node_id: int, widget: str, value: Any) -> None:
    node = _node_by_id(workflow.get("nodes") or []).get(node_id)
    if not node:
        raise KeyError(f"node id {node_id} not found")
    named = node.setdefault("widgets_values_named", {})
    named[widget] = value


def _set_node_source(inputs: dict[str, Any]) -> list | None:
    for key, val in inputs.items():
        if key == "Constant":
            continue
        if isinstance(val, list) and len(val) == 2:
            return [str(val[0]), int(val[1])]
    return None


def _inline_kj_bus(prompt: dict[str, dict]) -> dict[str, dict]:
    """Replace KJ SetNode/GetNode with direct links so /prompt does not need ComfyUI-KJNodes."""
    bus: dict[str, list] = {}
    drop: set[str] = set()
    for node_id, spec in prompt.items():
        class_type = spec.get("class_type")
        inputs = spec.get("inputs") or {}
        if class_type == "SetNode":
            drop.add(node_id)
            constant = inputs.get("Constant")
            src = _set_node_source(inputs)
            if isinstance(constant, str) and src is not None:
                bus[constant] = src
        elif class_type == "GetNode":
            drop.add(node_id)
    if not drop:
        return prompt

    def resolve(ref: Any) -> Any:
        if not isinstance(ref, list) or len(ref) != 2:
            return ref
        nid, slot = str(ref[0]), int(ref[1])
        if nid not in drop:
            return [nid, slot]
        spec = prompt.get(nid) or {}
        if spec.get("class_type") == "GetNode":
            constant = (spec.get("inputs") or {}).get("Constant")
            if isinstance(constant, str) and constant in bus:
                return resolve(bus[constant])
        return [nid, slot]

    out: dict[str, dict] = {}
    for node_id, spec in prompt.items():
        if node_id in drop or spec.get("class_type") in API_SKIP_NODE_TYPES:
            continue
        inputs = spec.get("inputs") or {}
        new_inputs = {k: resolve(v) for k, v in inputs.items()}
        out[node_id] = {"class_type": spec["class_type"], "inputs": new_inputs}
    return out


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
    prompt = _inline_kj_bus(prompt)
    return drop_empty_load_images(prompt)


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