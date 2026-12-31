#!/usr/bin/env python3
"""Queue gen_minimax_h3_image_manual on a running ComfyUI server (/prompt API)."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import uuid
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from comfy_workflow_api import (  # noqa: E402
    apply_patches_from_manifest,
    load_workflow_graph,
    prepare_headless_api,
    strip_optional_reference_images,
    workflow_to_prompt,
)

MANIFEST = ROOT / "workflows" / "image" / "generate" / "gen_minimax_h3_image_manual.agent.json"
WORKFLOW = ROOT / "workflows" / "image" / "generate" / "gen_minimax_h3_image_manual.json"


def _post_json(url: str, payload: dict, timeout: float = 120.0) -> dict:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _get_json(url: str, timeout: float = 60.0) -> dict:
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def queue_prompt(comfy_base: str, prompt: dict, *, client_id: str) -> str:
    base = comfy_base.rstrip("/")
    data = _post_json(f"{base}/prompt", {"prompt": prompt, "client_id": client_id})
    prompt_id = data.get("prompt_id")
    if not prompt_id:
        raise RuntimeError(f"ComfyUI /prompt did not return prompt_id: {data}")
    return str(prompt_id)


def wait_for_history(comfy_base: str, prompt_id: str, *, poll_s: float = 2.0, timeout_s: float = 3600.0) -> dict:
    base = comfy_base.rstrip("/")
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            hist = _get_json(f"{base}/history/{prompt_id}")
        except urllib.error.HTTPError as err:
            if err.code == 404:
                time.sleep(poll_s)
                continue
            raise
        entry = hist.get(prompt_id)
        if entry and entry.get("outputs"):
            return entry
        time.sleep(poll_s)
    raise TimeoutError(f"Timed out waiting for prompt {prompt_id}")


def extract_saved_paths(history_entry: dict) -> list[str]:
    paths: list[str] = []
    for node_out in (history_entry.get("outputs") or {}).values():
        for row in node_out.get("images") or []:
            fn = row.get("filename")
            sub = row.get("subfolder") or ""
            typ = row.get("type") or "output"
            if fn:
                parts = [p for p in (typ, sub, fn) if p]
                paths.append("/".join(parts))
        for text_key in ("text", "string"):
            val = node_out.get(text_key)
            if isinstance(val, list):
                paths.extend(str(x) for x in val if x)
            elif isinstance(val, str) and val.strip():
                paths.append(val.strip())
    return paths


def build_prompt(
    *,
    prompt_text: str,
    seed: int | None,
    megapixels: float | None,
    ratio: str | None,
    project: str | None,
    reference_images: list[str] | None,
    text_only: bool,
    manifest: dict,
) -> dict[str, dict]:
    graph = load_workflow_graph(WORKFLOW)
    params: dict = {"prompt": prompt_text}
    if seed is not None:
        params["seed"] = seed
    if megapixels is not None:
        params["megapixels"] = megapixels
    if ratio is not None:
        params["ratio"] = ratio
    if project is not None:
        params["project"] = project
    if reference_images:
        params["reference_images"] = reference_images
        text_only = False
    graph = apply_patches_from_manifest(graph, manifest, params)
    graph = prepare_headless_api(graph, manifest)
    cond_id = int((manifest.get("nodes") or {}).get("conditioning", {}).get("id", 16))
    if text_only:
        graph = strip_optional_reference_images(graph, conditioning_node_id=cond_id)
    return workflow_to_prompt(graph)


def main() -> int:
    parser = argparse.ArgumentParser(description="Queue MiniMax H3 Image manual workflow on ComfyUI.")
    parser.add_argument("--prompt", help="Full H3 Image prompt text")
    parser.add_argument("--prompt-file", type=Path, help="Read prompt from a UTF-8 text file")
    parser.add_argument("--seed", type=int, default=None, help="Sampler seed (random if omitted)")
    parser.add_argument("--megapixels", type=float, default=None, help="Output size megapixels (workflow default if omitted)")
    parser.add_argument("--ratio", default=None, help='Aspect ratio, e.g. 1:1, 16:9, 3:4')
    parser.add_argument("--project", default=None, help="Optional project subfolder for save mode project")
    parser.add_argument(
        "--reference-image",
        action="append",
        default=[],
        metavar="FILENAME",
        help="ComfyUI input filename for Picture 1–4 (in order); disables --text-only",
    )
    parser.add_argument(
        "--text-only",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Drop reference image inputs (default: true)",
    )
    parser.add_argument(
        "--comfy-url",
        default=os.environ.get("COMFYUI_URL", "http://127.0.0.1:8188"),
        help="ComfyUI server base URL (env COMFYUI_URL)",
    )
    parser.add_argument("--wait", action="store_true", help="Poll /history until the job finishes")
    parser.add_argument("--dry-run", action="store_true", help="Print API prompt JSON only")
    args = parser.parse_args()
    if args.prompt_file:
        prompt_text = args.prompt_file.read_text(encoding="utf-8").strip()
    elif args.prompt:
        prompt_text = args.prompt.strip()
    else:
        parser.error("Provide --prompt or --prompt-file")
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    seed = args.seed if args.seed is not None else (int(time.time() * 1000) % (2**63))
    api_prompt = build_prompt(
        prompt_text=prompt_text,
        seed=seed,
        megapixels=args.megapixels,
        ratio=args.ratio,
        project=args.project,
        reference_images=args.reference_image or None,
        text_only=args.text_only,
        manifest=manifest,
    )
    if args.dry_run:
        print(json.dumps({"prompt": api_prompt, "seed": seed}, indent=2))
        return 0
    client_id = str(uuid.uuid4())
    try:
        prompt_id = queue_prompt(args.comfy_url, api_prompt, client_id=client_id)
    except urllib.error.URLError as err:
        print(f"Failed to reach ComfyUI at {args.comfy_url}: {err}", file=sys.stderr)
        return 1
    print(json.dumps({"prompt_id": prompt_id, "seed": seed, "client_id": client_id}, indent=2))
    if args.wait:
        entry = wait_for_history(args.comfy_url, prompt_id)
        paths = extract_saved_paths(entry)
        print(json.dumps({"prompt_id": prompt_id, "outputs": paths, "status": entry.get("status")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())