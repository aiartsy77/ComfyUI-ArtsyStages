"""Build Drama 3 text-description voice design workflow (no reference audio)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from build_audio_workflows import Builder, artsy_props, props, validate

OUT = ROOT / "workflows" / "audio" / "drama3_t8_voice_design.json"
DRAMA_CNR = "comfyui-drama3-t8"
DRAMA_MODEL = r"audio\drama3-t8-fp8.safetensors"
DRAMA_CODEC = "drama3-codec.safetensors"

VOICE_DESCRIPTION = (
    "- Narrator: Adult woman, warm mid-range alto, clear studio diction, "
    "gentle confidence, neutral American accent, no gravel or breathiness."
)
SAMPLE_SCRIPT = "Narrator: The stars above whisper secrets only the night can keep."


def drama_props(name: str) -> dict:
    return props(name, cnr=DRAMA_CNR)


def add_string(b: Builder, title: str, value: str, pos: tuple[float, float]) -> int:
    return b.add_node(
        "PrimitiveString",
        pos,
        (280, 80),
        title=title,
        widgets=[value],
        widgets_named={"value": value},
        inputs=[{"name": "value", "type": "STRING", "widget": {"name": "value"}, "link": None}],
        outputs=[{"name": "STRING", "type": "STRING", "links": []}],
        color=("#232", "#353"),
    )


def build() -> dict:
    b = Builder()
    b.add_note(
        "Instructions",
        "Design a new voice from text (no reference clip): Voice description maps each role name to timbre "
        "(Characters field on Scene). Sample script is what they say (Role: spoken words); names must match.\n"
        "Leave references empty. Drama 3 synthesizes the voice from the character description only.\n"
        "Tune seed on the Scene node to explore variants; rerun until the timbre fits.\n"
        "Master chain matches voice_sample (gain → normalize → compress → limit), then Save Voice Sample "
        "and Save Voice Card with sample_kind generated.\n"
        "Models: checkpoints/" + DRAMA_MODEL.replace("\\", "/") + " and codec. Requires Comfyui-Drama-3.",
        (40, -300),
        (640, 260),
    )
    voice_desc = b.add_text("Voice description (characters)", VOICE_DESCRIPTION, (50, 40), (560, 200))
    sample_script = b.add_text("Sample script", SAMPLE_SCRIPT, (50, 280), (560, 120))
    char_name = add_string(b, "Voice character folder", "narrator", (50, 440))
    sample_name = add_string(b, "Voice sample file name", "designed", (50, 560))
    set_voice_desc = b.add_set("voice_description", "STRING", (680, 40))
    set_script = b.add_set("sample_script", "STRING", (680, 140))
    set_char = b.add_set("voice_character", "STRING", (680, 240))
    set_sample = b.add_set("voice_sample_name", "STRING", (680, 340))
    b.add_link(voice_desc, 0, set_voice_desc, 0, "STRING")
    b.add_link(sample_script, 0, set_script, 0, "STRING")
    b.add_link(char_name, 0, set_char, 0, "STRING")
    b.add_link(sample_name, 0, set_sample, 0, "STRING")

    loader = b.add_node(
        "T8DramaLoader",
        (50, 820),
        (370, 430),
        title="T8 Drama 3 · Load models",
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
        properties=drama_props("T8DramaLoader"),
        inputs=[],
        outputs=[{"name": "DRAMA3_T8_ENGINE", "type": "DRAMA3_T8_ENGINE", "links": []}],
    )
    set_engine = b.add_set("drama_engine", "DRAMA3_T8_ENGINE", (480, 900))
    b.add_link(loader, 0, set_engine, 0, "DRAMA3_T8_ENGINE")

    get_engine_gen = b.add_get("drama_engine", "DRAMA3_T8_ENGINE", (980, 40))
    get_script = b.add_get("sample_script", "STRING", (980, 140))
    get_chars = b.add_get("voice_description", "STRING", (980, 240))
    scene = b.add_node(
        "T8DramaScene",
        (1280, 40),
        (410, 600),
        title="T8 Drama 3 · Scene (voice from description)",
        widgets=[
            SAMPLE_SCRIPT,
            "",
            VOICE_DESCRIPTION,
            42,
            "fixed",
            240,
            "",
            "together",
            False,
            300,
            0.7,
            0.7,
            30,
            0,
            "custom",
        ],
        widgets_named={
            "script": SAMPLE_SCRIPT,
            "scene": "",
            "characters": VOICE_DESCRIPTION,
            "seed": 42,
            "control_after_generate": "fixed",
            "max_frames": 240,
            "seed_text": "",
            "generation_mode": "together",
            "split_long_text": False,
            "chunk_bytes": 300,
            "temperature": 0.7,
            "top_p": 0.7,
            "top_k": 30,
            "opening_retries": 0,
            "sampling_preset": "custom",
        },
        properties={**drama_props("T8DramaScene"), "drama3_t8_seed_control": "fixed"},
        inputs=[
            {"name": "engine", "type": "DRAMA3_T8_ENGINE", "link": None},
            {"name": "script", "type": "STRING", "widget": {"name": "script"}, "link": None},
            {"name": "scene", "type": "STRING", "widget": {"name": "scene"}, "link": None},
            {"name": "characters", "type": "STRING", "widget": {"name": "characters"}, "link": None},
            {"name": "seed", "type": "INT", "widget": {"name": "seed"}, "link": None},
            {"name": "max_frames", "type": "INT", "widget": {"name": "max_frames"}, "link": None},
            {"name": "references", "shape": 7, "type": "DRAMA3_T8_REFERENCES", "link": None},
            {"name": "seed_text", "type": "STRING", "widget": {"name": "seed_text"}, "link": None},
            {"name": "generation_mode", "type": "COMBO", "widget": {"name": "generation_mode"}, "link": None},
            {"name": "split_long_text", "type": "BOOLEAN", "widget": {"name": "split_long_text"}, "link": None},
            {"name": "chunk_bytes", "type": "INT", "widget": {"name": "chunk_bytes"}, "link": None},
            {"name": "temperature", "type": "FLOAT", "widget": {"name": "temperature"}, "link": None},
            {"name": "top_p", "type": "FLOAT", "widget": {"name": "top_p"}, "link": None},
            {"name": "top_k", "type": "INT", "widget": {"name": "top_k"}, "link": None},
            {"name": "opening_retries", "type": "INT", "widget": {"name": "opening_retries"}, "link": None},
            {"name": "sampling_preset", "type": "COMBO", "widget": {"name": "sampling_preset"}, "link": None},
            {"name": "session", "shape": 7, "type": "DRAMA3_T8_SESSION", "link": None},
        ],
        outputs=[{"name": "DRAMA3_T8_SESSION", "type": "DRAMA3_T8_SESSION", "links": []}],
    )
    b.add_link(get_engine_gen, 0, scene, 0, "DRAMA3_T8_ENGINE")
    b.add_link(get_script, 0, scene, 1, "STRING")
    b.add_link(get_chars, 0, scene, 3, "STRING")

    get_engine_dec = b.add_get("drama_engine", "DRAMA3_T8_ENGINE", (1740, 40))
    decode = b.add_node(
        "T8DramaDecode",
        (1740, 120),
        (370, 260),
        title="T8 Drama 3 · Decode audio",
        widgets=[-1, False, False, 0.75],
        widgets_named={
            "take_index": -1,
            "all_takes": False,
            "shorten_long_pauses": False,
            "max_pause_seconds": 0.75,
        },
        properties=drama_props("T8DramaDecode"),
        inputs=[
            {"name": "engine", "type": "DRAMA3_T8_ENGINE", "link": None},
            {"name": "session", "type": "DRAMA3_T8_SESSION", "link": None},
            {"name": "take_index", "type": "INT", "widget": {"name": "take_index"}, "link": None},
            {"name": "all_takes", "type": "BOOLEAN", "widget": {"name": "all_takes"}, "link": None},
            {"name": "shorten_long_pauses", "type": "BOOLEAN", "widget": {"name": "shorten_long_pauses"}, "link": None},
            {"name": "max_pause_seconds", "type": "FLOAT", "widget": {"name": "max_pause_seconds"}, "link": None},
        ],
        outputs=[
            {"name": "AUDIO", "type": "AUDIO", "links": []},
            {"name": "STRING", "type": "STRING", "links": []},
        ],
    )
    b.add_link(scene, 0, decode, 1, "DRAMA3_T8_SESSION")
    b.add_link(get_engine_dec, 0, decode, 0, "DRAMA3_T8_ENGINE")

    preview_raw = b.add_node(
        "PreviewAudio",
        (1740, 420),
        (370, 88),
        title="Preview (raw decode)",
        properties=props("PreviewAudio"),
        inputs=[{"name": "audio", "type": "AUDIO", "link": None}],
        outputs=[{"name": "audio", "type": "AUDIO", "links": []}],
    )
    b.add_link(decode, 0, preview_raw, 0, "AUDIO")

    set_generated = b.add_set("generated_audio", "AUDIO", (2160, 120))
    b.add_link(decode, 0, set_generated, 0, "AUDIO")
    set_transcript = b.add_set("generated_transcript", "STRING", (2160, 220))
    b.add_link(decode, 1, set_transcript, 0, "STRING")

    get_audio = b.add_get("generated_audio", "AUDIO", (2580, 40))

    def master_stage(typ: str, title: str, pos: tuple[float, float], widgets: list, widgets_named: dict, out_links: list[int]) -> int:
        node_id = b.add_node(
            typ,
            pos,
            (300, 150),
            title=title,
            widgets=widgets,
            widgets_named=widgets_named,
            properties=artsy_props(typ),
            inputs=[{"name": "audio", "type": "AUDIO", "link": None}],
            outputs=[{"name": "audio", "type": "AUDIO", "links": out_links}],
            color=("#223", "#335"),
        )
        return node_id

    gain = master_stage(
        "ArtsyStages_AudioGain",
        "Gain",
        (2580, 140),
        [True, 6.0],
        {"enabled": True, "gain_db": 6.0},
        [],
    )
    b.add_link(get_audio, 0, gain, 0, "AUDIO")
    norm = master_stage(
        "ArtsyStages_NormalizeAudio",
        "Normalize",
        (2920, 140),
        [True, "peak", 0.0, 24.0, 24.0],
        {"enabled": True, "mode": "peak", "target_db": 0.0, "max_boost_db": 24.0, "max_cut_db": 24.0},
        [],
    )
    b.add_link(gain, 0, norm, 0, "AUDIO")
    comp = master_stage(
        "ArtsyStages_CompressAudio",
        "Compress",
        (3260, 140),
        [True, -12.0, 4.0, 2.0, 50.0],
        {"enabled": True, "threshold_db": -12.0, "ratio": 4.0, "makeup_db": 2.0, "release_ms": 50.0},
        [],
    )
    b.add_link(norm, 0, comp, 0, "AUDIO")
    limit = master_stage(
        "ArtsyStages_LimitAudio",
        "Limit",
        (3600, 140),
        [True, -0.1, 0.5],
        {"enabled": True, "ceiling_db": -0.1, "lookahead_ms": 0.5},
        [],
    )
    b.add_link(comp, 0, limit, 0, "AUDIO")
    set_final = b.add_set("final_audio", "AUDIO", (3940, 140))
    b.add_link(limit, 0, set_final, 0, "AUDIO")

    get_final = b.add_get("final_audio", "AUDIO", (4280, 40))
    get_transcript = b.add_get("generated_transcript", "STRING", (4280, 140))
    get_char_save = b.add_get("voice_character", "STRING", (4280, 240))
    get_sample_save = b.add_get("voice_sample_name", "STRING", (4280, 340))

    save_sample = b.add_node(
        "ArtsyStages_SaveVoiceSample",
        (4620, 40),
        (360, 160),
        title="Save Voice Sample",
        widgets=["designed", "flac"],
        widgets_named={"sample_name": "designed", "format": "flac"},
        properties=artsy_props("ArtsyStages_SaveVoiceSample"),
        inputs=[
            {"name": "audio", "type": "AUDIO", "link": None},
            {"name": "sample_name", "type": "STRING", "widget": {"name": "sample_name"}, "link": None},
            {"name": "directory", "shape": 7, "type": "STRING", "link": None},
            {"name": "file_path", "shape": 7, "type": "STRING", "link": None},
        ],
        outputs=[
            {"name": "audio", "type": "AUDIO", "links": []},
            {"name": "saved_path", "type": "STRING", "links": []},
        ],
        color=("#232", "#353"),
    )
    b.add_link(get_final, 0, save_sample, 0, "AUDIO")
    b.add_link(get_sample_save, 0, save_sample, 1, "STRING")
    b.add_link(get_char_save, 0, save_sample, 2, "STRING")

    preview_final = b.add_node(
        "PreviewAudio",
        (4620, 240),
        (360, 88),
        title="Preview (mastered)",
        properties=props("PreviewAudio"),
        inputs=[{"name": "audio", "type": "AUDIO", "link": None}],
        outputs=[{"name": "audio", "type": "AUDIO", "links": []}],
    )
    b.add_link(get_final, 0, preview_final, 0, "AUDIO")

    save_card = b.add_node(
        "ArtsyStages_SaveVoiceCard",
        (5020, 40),
        (420, 520),
        title="Save Voice Card",
        widgets=[
            "",
            "narrator",
            "designed",
            "female",
            "generated",
            "normal",
            True,
            "",
            "",
        ],
        widgets_named={
            "transcript": "",
            "character": "narrator",
            "card_id": "designed",
            "gender": "female",
            "sample_kind": "generated",
            "tags": "normal",
            "overwrite": True,
            "project": "",
            "notes": "",
        },
        properties=artsy_props("ArtsyStages_SaveVoiceCard"),
        inputs=[
            {"name": "audio_path", "type": "STRING", "link": None},
            {"name": "transcript", "type": "STRING", "widget": {"name": "transcript"}, "link": None},
            {"name": "character", "type": "STRING", "widget": {"name": "character"}, "link": None},
            {"name": "card_id", "type": "STRING", "widget": {"name": "card_id"}, "link": None},
        ],
        outputs=[
            {"name": "card_path", "type": "STRING", "links": []},
            {"name": "yaml", "type": "STRING", "links": []},
        ],
        color=("#232", "#353"),
    )
    b.add_link(save_sample, 1, save_card, 0, "STRING")
    b.add_link(get_transcript, 0, save_card, 1, "STRING")
    b.add_link(get_char_save, 0, save_card, 2, "STRING")
    b.add_link(get_sample_save, 0, save_card, 3, "STRING")

    transcript_preview = b.add_node(
        "PreviewAny",
        (5020, 600),
        (420, 200),
        title="Generated transcript",
        properties=props("PreviewAny"),
        inputs=[{"name": "source", "type": "*", "link": None}],
        outputs=[{"name": "STRING", "type": "STRING", "links": []}],
    )
    b.add_link(get_transcript, 0, transcript_preview, 0, "STRING")

    groups = [
        {"id": 1, "title": "Prompt", "bounding": [20, -40, 920, 720], "color": "#3f789e", "flags": {}},
        {"id": 2, "title": "Model", "bounding": [20, 760, 920, 520], "color": "#3f789e", "flags": {}},
        {"id": 3, "title": "Generate", "bounding": [960, -40, 1300, 560], "color": "#3f789e", "flags": {}},
        {"id": 4, "title": "Master", "bounding": [2540, -40, 1500, 360], "color": "#3f789e", "flags": {}},
        {"id": 5, "title": "Preview and save", "bounding": [4100, -40, 1400, 880], "color": "#3f789e", "flags": {}},
    ]
    data = b.graph(groups, scale=0.55, offset=[120, 280])
    data["extra"]["linkPresentation"] = {
        str(link[0]): {"hidden": True} for link in data["links"] if link[5] == "DRAMA3_T8_ENGINE"
    }
    return data


def main() -> None:
    data = build()
    validate(data)
    OUT.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"Wrote {OUT} ({len(data['nodes'])} nodes, {len(data['links'])} links)")


if __name__ == "__main__":
    main()