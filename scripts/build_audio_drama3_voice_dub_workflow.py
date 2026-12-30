"""Build workflows/audio/drama3_t8_voice_dub.json (reference voice + source-sample dubbing)."""

from __future__ import annotations

import json
import uuid
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "workflows" / "audio" / "drama3_t8_voice_dub.json"

VER = "0.49.3"
UE = {"widget_ue_connectable": {}, "version": "8.0.1", "input_ue_unconnectable": {}}
DRAMA = "comfyui-drama3-t8"
DRAMA_VER = "7de957b4fb9d56804ce416b5d4f28375b09931ac"
ARTSY = "aiartsy77/ComfyUI-ArtsyStages"
ARTSY_VER = "6cf6d6964a97e13d08d73358bb7b83cf290eb9e9"
KJ = "kijai/ComfyUI-KJNodes"

DRAMA_MODEL = r"audio\drama3-t8-fp8.safetensors"
DRAMA_CODEC = "drama3-codec.safetensors"
ASR_MODEL = "qwen3-asr-06b.safetensors"

INSTRUCTIONS = (
    "Dub a source clip in a reference voice (T8 Drama 3).\n"
    "Reference Voice Card: timbre only — use a clean sample from voice_sample.json.\n"
    "Source Voice Card: the performance to match (words and delivery). "
    "Use ASR on (default) to transcribe the source audio; turn off to use the card transcript.\n"
    "Edit Generate max_frames if the source clip is long. This follows the transcript, not exact timing.\n"
    "For new text in a reference voice, use drama3_t8_voice_clone.json instead.\n"
    "Requires Comfyui-Drama-3 and Qwen3-ASR weights when ASR is enabled."
)


def drama_props(name: str) -> dict:
    return {
        "cnr_id": DRAMA,
        "ver": DRAMA_VER,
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


def core_props(name: str) -> dict:
    return {
        "cnr_id": "comfy-core",
        "ver": VER,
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
        extra: dict | None = None,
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
        if extra:
            node.update(extra)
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
                "ds": {"scale": 0.72, "offset": [120, 380]},
                "frontendVersion": "1.61.21",
            },
            "version": 0.4,
        }


def build() -> dict:
    b = Builder()
    b.add_node(
        "Note",
        (40, -320),
        (720, 260),
        title="Instructions",
        widgets=[INSTRUCTIONS],
        widgets_named={"text": INSTRUCTIONS},
        properties={"Node name for S&R": "Note"},
        inputs=[],
        outputs=[],
        color=("#432", "#653"),
    )
    loader = b.add_node(
        "T8DramaLoader",
        (40, 40),
        (370, 430),
        title="T8 Drama 3 · Load models",
        properties=drama_props("T8DramaLoader"),
        inputs=[],
        outputs=[{"name": "DRAMA3_T8_ENGINE", "type": "DRAMA3_T8_ENGINE", "links": []}],
        widgets=[
            DRAMA_MODEL,
            DRAMA_CODEC,
            12,
            "torch",
            "",
            "",
            "",
            "",
            "full",
            "auto",
            True,
            "ram",
        ],
        widgets_named={
            "model": DRAMA_MODEL,
            "codec": DRAMA_CODEC,
            "expert_cache_gb": 12,
            "gdn_backend": "torch",
            "model_path": "",
            "codec_path": "",
            "text_head_path": "",
            "line_head_path": "",
            "scene_head_mode": "full",
            "moe_backend": "auto",
            "cuda_graph": True,
            "expert_placement": "ram",
        },
    )
    ref_card = b.add_node(
        "ArtsyStages_SelectVoiceCard",
        (500, 40),
        (400, 150),
        title="Reference voice (timbre)",
        properties=artsy_props("ArtsyStages_SelectVoiceCard"),
        inputs=[],
        outputs=[
            {"name": "audio", "type": "AUDIO", "slot_index": 0, "links": []},
            {"name": "transcript", "type": "STRING", "slot_index": 1, "links": []},
            {"name": "gender", "type": "STRING", "slot_index": 2, "links": None},
            {"name": "sample_kind", "type": "STRING", "slot_index": 3, "links": None},
            {"name": "character", "type": "STRING", "slot_index": 4, "links": []},
            {"name": "project", "type": "STRING", "slot_index": 5, "links": None},
            {"name": "card_path", "type": "STRING", "slot_index": 6, "links": None},
        ],
        widgets=["", "", True],
        widgets_named={"card": "", "voice_card_picker": "", "force_mono": True},
        color=("#232", "#353"),
    )
    source_card = b.add_node(
        "ArtsyStages_SelectVoiceCard",
        (500, 240),
        (400, 150),
        title="Source performance (words / delivery)",
        properties=artsy_props("ArtsyStages_SelectVoiceCard"),
        inputs=[],
        outputs=[
            {"name": "audio", "type": "AUDIO", "slot_index": 0, "links": []},
            {"name": "transcript", "type": "STRING", "slot_index": 1, "links": []},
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
    use_asr = b.add_node(
        "PrimitiveBoolean",
        (500, 440),
        (240, 80),
        title="Transcribe source with ASR",
        widgets=[True],
        widgets_named={"value": True},
        inputs=[{"name": "value", "type": "BOOLEAN", "widget": {"name": "value"}, "link": None}],
        outputs=[{"name": "BOOLEAN", "type": "BOOLEAN", "links": []}],
        color=("#232", "#353"),
    )
    preview_source = b.add_node(
        "PreviewAudio",
        (500, 560),
        (400, 100),
        title="Preview source",
        properties=core_props("PreviewAudio"),
        inputs=[{"name": "audio", "type": "AUDIO", "link": None}],
        outputs=[{"name": "audio", "type": "AUDIO", "links": None}],
    )
    transcribe = b.add_node(
        "T8DramaTranscribe",
        (980, 240),
        (370, 380),
        title="T8 Drama 3 · Transcribe source",
        properties=drama_props("T8DramaTranscribe"),
        inputs=[
            {"name": "asr_model", "type": "COMBO", "widget": {"name": "asr_model"}, "link": None},
            {"name": "audio", "type": "AUDIO", "link": None},
            {"name": "language", "type": "COMBO", "widget": {"name": "language"}, "link": None},
            {"name": "context", "type": "STRING", "widget": {"name": "context"}, "link": None},
            {"name": "model_path", "type": "STRING", "widget": {"name": "model_path"}, "link": None},
            {"name": "max_new_tokens", "type": "INT", "widget": {"name": "max_new_tokens"}, "link": None},
        ],
        outputs=[
            {"name": "STRING", "type": "STRING", "links": []},
            {"name": "STRING", "type": "STRING", "links": []},
        ],
        widgets=[ASR_MODEL, "auto", "", "", 4096],
        widgets_named={
            "asr_model": ASR_MODEL,
            "language": "auto",
            "context": "",
            "model_path": "",
            "max_new_tokens": 4096,
        },
    )
    transcript_switch = b.add_node(
        "ComfySwitchNode",
        (980, 660),
        (280, 110),
        title="ASR or card transcript",
        properties=core_props("ComfySwitchNode"),
        widgets=[True],
        widgets_named={"switch": True},
        inputs=[
            {"name": "switch", "type": "BOOLEAN", "widget": {"name": "switch"}, "link": None},
            {"name": "on_false", "type": "STRING", "link": None},
            {"name": "on_true", "type": "STRING", "link": None},
        ],
        outputs=[{"name": "output", "type": "STRING", "links": []}],
    )
    preview_transcript = b.add_node(
        "PreviewAny",
        (1320, 660),
        (360, 200),
        title="Script for generation",
        properties=core_props("PreviewAny"),
        inputs=[{"name": "source", "type": "*", "link": None}],
        outputs=[{"name": "STRING", "type": "STRING", "links": []}],
    )
    reference = b.add_node(
        "T8DramaReference",
        (980, 40),
        (370, 280),
        title="T8 Drama 3 · Encode reference",
        properties=drama_props("T8DramaReference"),
        inputs=[
            {"name": "engine", "type": "DRAMA3_T8_ENGINE", "link": None},
            {"name": "audio", "type": "AUDIO", "link": None},
            {
                "name": "transcript",
                "type": "STRING",
                "widget": {"name": "transcript"},
                "link": None,
            },
            {"name": "name", "type": "STRING", "widget": {"name": "name"}, "link": None},
            {"name": "previous", "shape": 7, "type": "DRAMA3_T8_REFERENCES", "link": None},
        ],
        outputs=[
            {"name": "DRAMA3_T8_REFERENCES", "type": "DRAMA3_T8_REFERENCES", "links": []}
        ],
        widgets=[
            "Exact words spoken in the reference clip.",
            "Speaker",
            False,
            False,
        ],
        widgets_named={
            "transcript": "Exact words spoken in the reference clip.",
            "name": "Speaker",
            "trim_silence": False,
            "normalize": False,
        },
    )
    session = b.add_node(
        "T8DramaSession",
        (1420, 40),
        (370, 260),
        title="T8 Drama 3 · New session",
        properties=drama_props("T8DramaSession"),
        inputs=[
            {"name": "references", "shape": 7, "type": "DRAMA3_T8_REFERENCES", "link": None}
        ],
        outputs=[{"name": "DRAMA3_T8_SESSION", "type": "DRAMA3_T8_SESSION", "links": []}],
        widgets=[""],
        widgets_named={"direction": ""},
    )
    generate = b.add_node(
        "T8DramaGenerate",
        (1840, 40),
        (370, 540),
        title="T8 Drama 3 · Generate dubbed line",
        properties={**drama_props("T8DramaGenerate"), "drama3_t8_seed_control": "fixed"},
        inputs=[
            {"name": "engine", "type": "DRAMA3_T8_ENGINE", "link": None},
            {
                "name": "text",
                "type": "STRING",
                "widget": {"name": "text"},
                "link": None,
            },
            {"name": "session", "shape": 7, "type": "DRAMA3_T8_SESSION", "link": None},
        ],
        outputs=[{"name": "DRAMA3_T8_SESSION", "type": "DRAMA3_T8_SESSION", "links": []}],
        widgets=[
            "speech",
            "",
            "",
            300,
            42,
            "fixed",
            0.7,
            0.7,
            30,
            600,
            "",
            0,
            "custom",
            False,
        ],
        widgets_named={
            "mode": "speech",
            "text": "",
            "lookahead": "",
            "chunk_bytes": 300,
            "seed": 42,
            "control_after_generate": "fixed",
            "temperature": 0.7,
            "top_p": 0.7,
            "top_k": 30,
            "max_frames": 600,
            "seed_text": "",
            "opening_retries": 0,
            "sampling_preset": "custom",
            "replace_delivery_tags": False,
        },
    )
    decode = b.add_node(
        "T8DramaDecode",
        (2260, 40),
        (370, 260),
        title="T8 Drama 3 · Decode audio",
        properties=drama_props("T8DramaDecode"),
        inputs=[
            {"name": "engine", "type": "DRAMA3_T8_ENGINE", "link": None},
            {"name": "session", "type": "DRAMA3_T8_SESSION", "link": None},
        ],
        outputs=[
            {"name": "AUDIO", "type": "AUDIO", "links": []},
            {"name": "STRING", "type": "STRING", "links": []},
        ],
        widgets=[-1, False, False, 0.75],
        widgets_named={
            "take_index": -1,
            "all_takes": False,
            "shorten_long_pauses": False,
            "max_pause_seconds": 0.75,
        },
    )
    preview_out = b.add_node(
        "PreviewAudio",
        (2680, 40),
        (360, 100),
        title="Preview dubbed",
        properties=core_props("PreviewAudio"),
        inputs=[{"name": "audio", "type": "AUDIO", "link": None}],
        outputs=[{"name": "audio", "type": "AUDIO", "links": None}],
    )
    save = b.add_node(
        "SaveAudioAdvanced",
        (2680, 180),
        (420, 140),
        title="Save dubbed audio",
        properties=core_props("SaveAudioAdvanced"),
        widgets=["audio/voice/drama3_dub", "flac"],
        widgets_named={"filename_prefix": "audio/voice/drama3_dub", "format": "flac"},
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
    preview_gen_tx = b.add_node(
        "PreviewAny",
        (2260, 360),
        (370, 200),
        title="Generated transcript",
        properties=core_props("PreviewAny"),
        inputs=[{"name": "source", "type": "*", "link": None}],
        outputs=[{"name": "STRING", "type": "STRING", "links": []}],
    )

    b.add_link(loader, 0, reference, 0, "DRAMA3_T8_ENGINE")
    b.add_link(ref_card, 0, reference, 1, "AUDIO")
    b.add_link(ref_card, 1, reference, 2, "STRING")
    b.add_link(ref_card, 4, reference, 3, "STRING")
    b.add_link(reference, 0, session, 0, "DRAMA3_T8_REFERENCES")
    b.add_link(source_card, 0, transcribe, 1, "AUDIO")
    b.add_link(source_card, 0, preview_source, 0, "AUDIO")
    b.add_link(transcribe, 0, transcript_switch, 2, "STRING")
    b.add_link(source_card, 1, transcript_switch, 1, "STRING")
    b.add_link(use_asr, 0, transcript_switch, 0, "BOOLEAN")
    b.add_link(transcript_switch, 0, preview_transcript, 0, "STRING")
    b.add_link(transcript_switch, 0, generate, 1, "STRING")
    b.add_link(loader, 0, generate, 0, "DRAMA3_T8_ENGINE")
    b.add_link(session, 0, generate, 2, "DRAMA3_T8_SESSION")
    b.add_link(loader, 0, decode, 0, "DRAMA3_T8_ENGINE")
    b.add_link(generate, 0, decode, 1, "DRAMA3_T8_SESSION")
    b.add_link(decode, 0, preview_out, 0, "AUDIO")
    b.add_link(decode, 0, save, 0, "AUDIO")
    b.add_link(decode, 1, preview_gen_tx, 0, "STRING")

    groups = [
        {"id": 1, "title": "Models", "bounding": [20, 0, 420, 500], "color": "#3f789e", "flags": {}},
        {
            "id": 2,
            "title": "Reference and source",
            "bounding": [460, 0, 480, 720],
            "color": "#3f789e",
            "flags": {},
        },
        {
            "id": 3,
            "title": "Transcript",
            "bounding": [960, 200, 760, 700],
            "color": "#3f789e",
            "flags": {},
        },
        {
            "id": 4,
            "title": "Generate and save",
            "bounding": [960, 0, 2160, 600],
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
    for link_id, src, src_slot, dst, dst_slot, typ in data["links"]:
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