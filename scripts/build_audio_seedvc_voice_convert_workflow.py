"""Build workflows/audio/seedvc_voice_convert.json (Seed-VC timbre transfer)."""

from __future__ import annotations

import json
import uuid
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "workflows" / "audio" / "seedvc_voice_convert.json"

VER = "0.49.3"
UE = {"widget_ue_connectable": {}, "version": "8.0.1", "input_ue_unconnectable": {}}
ARTSY = "aiartsy77/ComfyUI-ArtsyStages"
ARTSY_VER = "6cf6d6964a97e13d08d73358bb7b83cf290eb9e9"
TIMBRE = "ComfyUI-Timbre-Transfer"

INSTRUCTIONS = (
    "Seed-VC voice conversion: keep the source performance (timing, delivery, pitch); "
    "swap timbre to the target voice.\n"
    "Source performance: full clip to convert (Load Audio). Wire video extract nodes here if needed.\n"
    "Target voice: Select Voice Card — 10–20 s clean speech from voice_sample.json.\n"
    "length_adjust 1.0 preserves timing. auto_f0_adjust off keeps source pitch; enable for cross-gender.\n"
    "Stereo restore keeps ambience from the source recording around the converted voice.\n"
    "Requires ComfyUI-Timbre-Transfer (ethanfel). Install deps with ComfyUI's Python "
    "(Windows portable, from ComfyUI\\custom_nodes: ..\\..\\python_embeded\\python.exe -m pip install -r …). "
    "Models auto-download to models/seed_vc on first run."
)


def core_props(name: str) -> dict:
    return {
        "cnr_id": "comfy-core",
        "ver": VER,
        "Node name for S&R": name,
        "ue_properties": deepcopy(UE),
    }


def artsy_props(name: str) -> dict:
    return {
        "aux_id": ARTSY,
        "ver": ARTSY_VER,
        "Node name for S&R": name,
        "ue_properties": deepcopy(UE),
    }


def seedvc_props(name: str) -> dict:
    return {
        "Node name for S&R": name,
        "ue_properties": deepcopy(UE),
    }


class Builder:
    def __init__(self) -> None:
        self.nodes: list[dict] = []
        self.links: list[list] = []
        self.nid = 0
        self.lid = 0

    def add_node(
        self,
        type_: str,
        pos: tuple[float, float],
        size: tuple[float, float],
        *,
        title: str | None = None,
        widgets: list | None = None,
        widgets_named: dict | None = None,
        properties: dict | None = None,
        inputs: list | None = None,
        outputs: list | None = None,
        color: tuple[str, str] | None = None,
    ) -> int:
        self.nid += 1
        node = {
            "id": self.nid,
            "type": type_,
            "pos": [float(pos[0]), float(pos[1])],
            "size": [float(size[0]), float(size[1])],
            "flags": {},
            "order": 0,
            "mode": 0,
            "properties": properties or core_props(type_),
            "inputs": inputs if inputs is not None else [],
            "outputs": outputs if outputs is not None else [],
        }
        if title:
            node["title"] = title
        if widgets is not None:
            node["widgets_values"] = widgets
        if widgets_named is not None:
            node["widgets_values_named"] = widgets_named
        if color:
            node["color"], node["bgcolor"] = color
        self.nodes.append(node)
        return self.nid

    def add_link(self, src: int, src_slot: int, dst: int, dst_slot: int, typ: str) -> int:
        self.lid += 1
        self.links.append([self.lid, src, src_slot, dst, dst_slot, typ])
        src_node = next(n for n in self.nodes if n["id"] == src)
        out = src_node["outputs"][src_slot]
        out.setdefault("links", [])
        if out["links"] is None:
            out["links"] = []
        if self.lid not in out["links"]:
            out["links"].append(self.lid)
        dst_node = next(n for n in self.nodes if n["id"] == dst)
        dst_node["inputs"][dst_slot]["link"] = self.lid
        return self.lid

    def graph(self, groups: list[dict]) -> dict:
        return {
            "id": str(uuid.uuid4()),
            "revision": 0,
            "last_node_id": self.nid,
            "last_link_id": self.lid,
            "nodes": self.nodes,
            "links": self.links,
            "groups": groups,
            "config": {},
            "extra": {
                "ds": {"scale": 0.78, "offset": [100, 120]},
                "frontendVersion": "1.61.21",
            },
            "version": 0.4,
        }


def build() -> dict:
    b = Builder()
    b.add_node(
        "Note",
        (40, -300),
        (780, 240),
        title="Instructions",
        widgets=[INSTRUCTIONS],
        widgets_named={"text": INSTRUCTIONS},
        properties={"Node name for S&R": "Note"},
        inputs=[],
        outputs=[],
        color=("#432", "#653"),
    )
    loader = b.add_node(
        "SeedVCModelLoader",
        (40, 40),
        (340, 150),
        title="Seed-VC 44.1k (auto-download)",
        properties=seedvc_props("SeedVCModelLoader"),
        inputs=[
            {"name": "device", "type": "COMBO", "widget": {"name": "device"}, "link": None},
            {"name": "precision", "type": "COMBO", "widget": {"name": "precision"}, "link": None},
            {
                "name": "download_missing",
                "type": "BOOLEAN",
                "widget": {"name": "download_missing"},
                "link": None,
            },
        ],
        outputs=[{"name": "model", "type": "SEEDVC_MODEL", "links": []}],
        widgets=["auto", "auto", True],
        widgets_named={"device": "auto", "precision": "auto", "download_missing": True},
    )
    source = b.add_node(
        "LoadAudio",
        (40, 240),
        (340, 180),
        title="Source performance (keep timing)",
        properties=core_props("LoadAudio"),
        inputs=[
            {"name": "audio", "type": "COMBO", "widget": {"name": "audio"}, "link": None},
            {"name": "audioUI", "type": "AUDIO_UI", "widget": {"name": "audioUI"}, "link": None},
            {"name": "upload", "type": "AUDIOUPLOAD", "widget": {"name": "upload"}, "link": None},
        ],
        outputs=[{"name": "AUDIO", "type": "AUDIO", "links": []}],
        widgets=[None, None, None],
    )
    target_card = b.add_node(
        "ArtsyStages_SelectVoiceCard",
        (40, 460),
        (400, 150),
        title="Target voice (timbre)",
        properties=artsy_props("ArtsyStages_SelectVoiceCard"),
        inputs=[],
        outputs=[
            {"name": "audio", "type": "AUDIO", "slot_index": 0, "links": []},
            {"name": "transcript", "type": "STRING", "slot_index": 1, "links": None},
            {"name": "gender", "type": "STRING", "slot_index": 2, "links": None},
            {"name": "sample_kind", "type": "STRING", "slot_index": 3, "links": None},
            {"name": "character", "type": "STRING", "slot_index": 4, "links": None},
            {"name": "project", "type": "STRING", "slot_index": 5, "links": None},
            {"name": "card_path", "type": "STRING", "slot_index": 6, "links": None},
        ],
        widgets=["", "", True],
        widgets_named={"card": "", "voice_card_picker": "", "force_mono": True},
        color=("#232", "#353"),
    )
    preview_source = b.add_node(
        "PreviewAudio",
        (40, 650),
        (340, 90),
        title="Preview source",
        properties=core_props("PreviewAudio"),
        inputs=[{"name": "audio", "type": "AUDIO", "link": None}],
        outputs=[{"name": "audio", "type": "AUDIO", "links": None}],
    )
    preview_target = b.add_node(
        "PreviewAudio",
        (420, 460),
        (340, 90),
        title="Preview target reference",
        properties=core_props("PreviewAudio"),
        inputs=[{"name": "audio", "type": "AUDIO", "link": None}],
        outputs=[{"name": "audio", "type": "AUDIO", "links": None}],
    )
    seed = b.add_node(
        "SeedNode",
        (420, 580),
        (270, 90),
        title="Seed",
        widgets=[0, "fixed"],
        widgets_named={"seed": 0, "control_after_generate": "fixed"},
        inputs=[{"name": "seed", "type": "INT", "widget": {"name": "seed"}, "link": None}],
        outputs=[{"name": "seed", "type": "INT", "links": []}],
    )
    convert = b.add_node(
        "SeedVCVoiceConversion",
        (820, 40),
        (430, 650),
        title="Seed-VC voice conversion",
        properties=seedvc_props("SeedVCVoiceConversion"),
        inputs=[
            {"name": "source_audio", "type": "AUDIO", "link": None},
            {"name": "target_voice", "type": "AUDIO", "link": None},
            {
                "name": "timbre_strength",
                "type": "FLOAT",
                "widget": {"name": "timbre_strength"},
                "link": None,
            },
            {
                "name": "diffusion_steps",
                "type": "INT",
                "widget": {"name": "diffusion_steps"},
                "link": None,
            },
            {"name": "cfg_rate", "type": "FLOAT", "widget": {"name": "cfg_rate"}, "link": None},
            {
                "name": "reference_seconds",
                "type": "FLOAT",
                "widget": {"name": "reference_seconds"},
                "link": None,
            },
            {
                "name": "auto_f0_adjust",
                "type": "BOOLEAN",
                "widget": {"name": "auto_f0_adjust"},
                "link": None,
            },
            {"name": "pitch_shift", "type": "INT", "widget": {"name": "pitch_shift"}, "link": None},
            {
                "name": "length_adjust",
                "type": "FLOAT",
                "widget": {"name": "length_adjust"},
                "link": None,
            },
            {"name": "seed", "type": "INT", "widget": {"name": "seed"}, "link": None},
            {
                "name": "output_gain_db",
                "type": "FLOAT",
                "widget": {"name": "output_gain_db"},
                "link": None,
            },
            {
                "name": "peak_protection",
                "type": "BOOLEAN",
                "widget": {"name": "peak_protection"},
                "link": None,
            },
            {
                "name": "peak_ceiling_db",
                "type": "FLOAT",
                "widget": {"name": "peak_ceiling_db"},
                "link": None,
            },
            {"name": "model", "type": "SEEDVC_MODEL", "link": None},
        ],
        outputs=[{"name": "audio", "type": "AUDIO", "links": []}],
        widgets=[1.0, 30, 0.7, 20.0, False, 0, 1.0, 0, 0.0, True, -1.0],
        widgets_named={
            "timbre_strength": 1.0,
            "diffusion_steps": 30,
            "cfg_rate": 0.7,
            "reference_seconds": 20.0,
            "auto_f0_adjust": False,
            "pitch_shift": 0,
            "length_adjust": 1.0,
            "seed": 0,
            "output_gain_db": 0.0,
            "peak_protection": True,
            "peak_ceiling_db": -1.0,
        },
    )
    restore = b.add_node(
        "SeedVCRestoreOriginalStereo",
        (1300, 40),
        (470, 500),
        title="Restore source stereo width",
        properties=seedvc_props("SeedVCRestoreOriginalStereo"),
        inputs=[
            {"name": "converted_mono", "type": "AUDIO", "link": None},
            {"name": "original_stereo", "type": "AUDIO", "link": None},
            {
                "name": "stereo_width_percent",
                "type": "FLOAT",
                "widget": {"name": "stereo_width_percent"},
                "link": None,
            },
            {
                "name": "center_leak_reduction_percent",
                "type": "FLOAT",
                "widget": {"name": "center_leak_reduction_percent"},
                "link": None,
            },
            {
                "name": "side_highpass_hz",
                "type": "FLOAT",
                "widget": {"name": "side_highpass_hz"},
                "link": None,
            },
            {
                "name": "side_lowpass_hz",
                "type": "FLOAT",
                "widget": {"name": "side_lowpass_hz"},
                "link": None,
            },
            {
                "name": "peak_protection",
                "type": "BOOLEAN",
                "widget": {"name": "peak_protection"},
                "link": None,
            },
            {
                "name": "peak_ceiling_db",
                "type": "FLOAT",
                "widget": {"name": "peak_ceiling_db"},
                "link": None,
            },
        ],
        outputs=[
            {"name": "stereo_audio", "type": "AUDIO", "links": []},
            {"name": "stereo_report", "type": "STRING", "links": None},
        ],
        widgets=[100.0, 100.0, 100.0, 18000.0, True, -1.0],
        widgets_named={
            "stereo_width_percent": 100.0,
            "center_leak_reduction_percent": 100.0,
            "side_highpass_hz": 100.0,
            "side_lowpass_hz": 18000.0,
            "peak_protection": True,
            "peak_ceiling_db": -1.0,
        },
    )
    measure = b.add_node(
        "ArtsyStages_MeasureAudioLevels",
        (1820, 40),
        (300, 90),
        title="Measure levels",
        properties=artsy_props("ArtsyStages_MeasureAudioLevels"),
        inputs=[{"name": "audio", "type": "AUDIO", "link": None}],
        outputs=[
            {"name": "audio", "type": "AUDIO", "links": []},
            {"name": "peak_db", "type": "FLOAT", "links": []},
            {"name": "rms_db", "type": "FLOAT", "links": []},
        ],
        color=("#223", "#335"),
    )
    limit = b.add_node(
        "ArtsyStages_LimitAudio",
        (1820, 160),
        (300, 130),
        title="Limit (optional)",
        properties=artsy_props("ArtsyStages_LimitAudio"),
        widgets=[False, -1.0, 0.0],
        widgets_named={"enabled": False, "ceiling_db": -1.0, "lookahead_ms": 0.0},
        inputs=[{"name": "audio", "type": "AUDIO", "link": None}],
        outputs=[{"name": "audio", "type": "AUDIO", "links": []}],
        color=("#223", "#335"),
    )
    preview_out = b.add_node(
        "PreviewAudio",
        (1820, 320),
        (360, 100),
        title="Preview converted",
        properties=core_props("PreviewAudio"),
        inputs=[{"name": "audio", "type": "AUDIO", "link": None}],
        outputs=[{"name": "audio", "type": "AUDIO", "links": None}],
    )
    save = b.add_node(
        "SaveAudioAdvanced",
        (1820, 460),
        (420, 140),
        title="Save converted audio",
        properties=core_props("SaveAudioAdvanced"),
        widgets=["audio/voice/seedvc_convert", "flac"],
        widgets_named={"filename_prefix": "audio/voice/seedvc_convert", "format": "flac"},
        inputs=[
            {"name": "audio", "type": "AUDIO", "link": None},
            {
                "name": "filename_prefix",
                "type": "STRING",
                "widget": {"name": "filename_prefix"},
                "link": None,
            },
            {
                "name": "format",
                "type": "COMFY_DYNAMICCOMBO_V3",
                "widget": {"name": "format"},
                "link": None,
            },
        ],
        outputs=[{"name": "audio", "type": "AUDIO", "links": []}],
    )

    b.add_link(loader, 0, convert, 13, "SEEDVC_MODEL")
    b.add_link(source, 0, convert, 0, "AUDIO")
    b.add_link(target_card, 0, convert, 1, "AUDIO")
    b.add_link(seed, 0, convert, 9, "INT")
    b.add_link(convert, 0, restore, 0, "AUDIO")
    b.add_link(source, 0, restore, 1, "AUDIO")
    b.add_link(source, 0, preview_source, 0, "AUDIO")
    b.add_link(target_card, 0, preview_target, 0, "AUDIO")
    b.add_link(restore, 0, measure, 0, "AUDIO")
    b.add_link(measure, 0, limit, 0, "AUDIO")
    b.add_link(limit, 0, preview_out, 0, "AUDIO")
    b.add_link(limit, 0, save, 0, "AUDIO")

    groups = [
        {"id": 1, "title": "Model", "bounding": [20, 0, 400, 220], "color": "#3f789e", "flags": {}},
        {
            "id": 2,
            "title": "Source and target",
            "bounding": [20, 200, 760, 580],
            "color": "#3f789e",
            "flags": {},
        },
        {
            "id": 3,
            "title": "Seed-VC convert",
            "bounding": [800, 0, 960, 720],
            "color": "#3f789e",
            "flags": {},
        },
        {
            "id": 4,
            "title": "Stereo and save",
            "bounding": [1280, 0, 1000, 640],
            "color": "#3f789e",
            "flags": {},
        },
    ]
    return b.graph(groups)


def validate(data: dict) -> None:
    nodes = {n["id"]: n for n in data["nodes"]}
    if data["last_node_id"] != max(nodes):
        raise ValueError("last_node_id mismatch")
    if data["last_link_id"] != max((link[0] for link in data["links"]), default=0):
        raise ValueError("last_link_id mismatch")
    for link_id, src, src_slot, dst, dst_slot, _typ in data["links"]:
        src_node = nodes[src]
        dst_node = nodes[dst]
        if link_id not in (src_node["outputs"][src_slot].get("links") or []):
            raise ValueError(f"link {link_id}: source output not wired")
        if dst_node["inputs"][dst_slot]["link"] != link_id:
            raise ValueError(f"link {link_id}: dest input not wired")


def main() -> None:
    data = build()
    validate(data)
    OUT.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"Wrote {OUT} ({len(data['nodes'])} nodes, {len(data['links'])} links)")


if __name__ == "__main__":
    main()