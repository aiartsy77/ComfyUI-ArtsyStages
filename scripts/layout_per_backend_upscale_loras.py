"""Tighten per-backend LoRA layout and clear remaining overlaps."""

from __future__ import annotations

import json
import sys
from pathlib import Path

DEFAULT_WORKFLOW = Path(__file__).resolve().parents[1] / "workflows" / "sampler_polish_upscale_face_eye.json"

# Restore Get nodes that the previous layout pass nudged.
RESTORE_POS = {
    424: [11595.680473663162, 2450.687272727084],
    425: [13480.337835725288, 2449.0],
    427: [15497.315185205014, 2361.0],
    438: [13080.641383440234, 2357.186461119589],
    441: [23081.7672329418, 2431.999999999999],
    470: [17405.622566833503, 2361.0000000000005],
    484: [19313.92994846199, 2360.999999999999],
    498: [21222.23733009048, 2360.999999999999],
}

# After restore, park overlapping Get nodes in the left column.
PARK_POS = {
    424: [10757.238702770523, 2188.0],
    425: [12618.964283075426, 2292.0],
    427: [14576.9, 2268.0],
    441: [22228.529270318693, 2310.0],
    470: [16485.193477714754, 2268.0],
    484: [18393.500859343243, 2268.0],
    498: [20301.80824097173, 2268.0],
}


def node_by_id(nodes: list[dict], node_id: int) -> dict:
    return next(node for node in nodes if node["id"] == node_id)


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_WORKFLOW
    data = json.loads(path.read_text(encoding="utf-8"))
    nodes = data["nodes"]

    for node_id, pos in RESTORE_POS.items():
        node_by_id(nodes, node_id)["pos"] = list(pos)

    # Turbo: keep Apply left of KSampler.
    apply_turbo = node_by_id(nodes, 507)
    apply_turbo["pos"] = [9688.0, 2386.0]
    ksampler_turbo = node_by_id(nodes, 362)
    ksampler_turbo["pos"] = [10028.0, float(ksampler_turbo["pos"][1])]

    # Flux Dev: keep Apply right of the wider VAE loader.
    apply_flux = node_by_id(nodes, 509)
    vae_flux = node_by_id(nodes, 451)
    apply_flux["pos"] = [float(vae_flux["pos"][0]) + float(vae_flux["size"][0]) + 20, 2386.0]

    for node_id, pos in PARK_POS.items():
        node_by_id(nodes, node_id)["pos"] = list(pos)

    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"Updated {path}")


if __name__ == "__main__":
    main()
