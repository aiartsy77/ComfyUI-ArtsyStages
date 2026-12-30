"""Build ArtsyStages music, cinematic score, and sound-effect workflows."""

from __future__ import annotations

import json
import uuid
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MUSIC_OUT = ROOT / "workflows" / "audio" / "music_minimax_music_3.json"
CINEMATIC_OUT = ROOT / "workflows" / "audio" / "music_cinematic_yue2.json"
SFX_OUT = ROOT / "workflows" / "audio" / "sfx_stable_audio_3.json"

VER = "0.49.3"
UE = {"widget_ue_connectable": {}, "version": "8.0.1", "input_ue_unconnectable": {}}
KJ = "kijai/ComfyUI-KJNodes"
ARTSY = "aiartsy77/ComfyUI-ArtsyStages"

MUSIC_UNET = r"minimax\minimax_music3_dit_fp16.safetensors"
MUSIC_CLIP = "minimax_music3_text_encoder_pruned_int8_convrot.safetensors"
MUSIC_VAE = "minimax_music3_dav.safetensors"
SFX_CKPT = r"audio\stable_audio_3_small_sfx.safetensors"
SFX_CLIP = "t5gemma_b_b_ul2.safetensors"
YUE2_CKPT = r"audio\yue2_3b_int8_convrot.safetensors"
YUE2_LORA_INST = r"yue2\ar_lora_inst_v3abc_comfyui.safetensors"
YUE2_LORA_TSFH_AR = r"yue2\yue2-steps-from-hell\adapter-ar-195\lora.safetensors"
YUE2_LORA_TSFH_NAR = r"yue2\yue2-steps-from-hell\adapter-nar-194\lora.safetensors"

MUSIC_CAPTION = (
    "Global Metadata: Cinematic underscore, slow 72 BPM, D minor. Warm analog strings, "
    "soft piano motifs, low cello drones, and restrained percussion. Studio recording, "
    "wide stereo, clean high-fidelity mix. Entirely instrumental.\n\n"
    "Vocal Details: Purely instrumental. No singing, spoken words, choir, or vocal textures.\n\n"
    "Arrangement: Intro with sparse piano and low strings. Main section adds a gentle "
    "pulse and sustained pads. Outro lets the piano motif fade with a long reverb tail."
)
MUSIC_LYRICS = "[Instrumental]"
CINEMATIC_STYLE = (
    "Instrumental cinematic orchestral score, slow 68 BPM, D minor. Warm strings, "
    "solo piano, low cello drones, sparse woodwinds, wide film mix. Moody and melodic, "
    "gentle development, no drums, no heavy rhythm, no singing, no choir, purely instrumental."
)
CINEMATIC_LYRICS = "[instrumental]\n\n[intro]\n\n[build]\n\n[climax]\n\n[outro]"
SFX_PROMPT = (
    "Wooden door creaking open slowly in an old house, close perspective, dry wood "
    "texture, short echoing interior, realistic foley."
)


def props(name: str, *, cnr: str = "comfy-core", aux: str = "") -> dict:
    data = {
        "cnr_id": cnr,
        "ver": VER,
        "Node name for S&R": name,
        "ue_properties": deepcopy(UE),
    }
    if aux:
        data["aux_id"] = aux
    return data


def artsy_props(name: str) -> dict:
    return props(name, aux=ARTSY)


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
        collapsed: bool = False,
    ) -> int:
        self.nid += 1
        node = {
            "id": self.nid,
            "type": type_,
            "pos": [float(pos[0]), float(pos[1])],
            "size": [float(size[0]), float(size[1])],
            "flags": {"collapsed": True} if collapsed else {},
            "order": 0,
            "mode": 0,
            "properties": properties or props(type_),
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

    def add_set(self, name: str, typ: str, pos: tuple[float, float]) -> int:
        return self.add_node(
            "SetNode",
            pos,
            (220, 60),
            title=f"Set_{name}",
            widgets=[name],
            widgets_named={"Constant": name},
            properties={
                "Node name for S&R": "SetNode",
                "aux_id": KJ,
                "previousName": name,
                "ue_properties": deepcopy(UE),
            },
            inputs=[{"name": typ, "type": typ, "link": None}],
            outputs=[{"name": typ, "type": typ, "links": []}],
            collapsed=True,
        )

    def add_get(self, name: str, typ: str, pos: tuple[float, float]) -> int:
        return self.add_node(
            "GetNode",
            pos,
            (220, 60),
            title=f"Get_{name}",
            widgets=[name],
            widgets_named={"Constant": name},
            properties={
                "Node name for S&R": "GetNode",
                "aux_id": KJ,
                "ue_properties": deepcopy(UE),
            },
            inputs=[],
            outputs=[{"name": typ, "type": typ, "links": []}],
            collapsed=True,
        )

    def add_note(self, title: str, text: str, pos: tuple[float, float], size: tuple[float, float]) -> int:
        return self.add_node(
            "Note",
            pos,
            size,
            title=title,
            widgets=[text],
            widgets_named={"text": text},
            properties={"Node name for S&R": "Note"},
            inputs=[],
            outputs=[],
            color=("#432", "#653"),
        )

    def add_text(self, title: str, text: str, pos: tuple[float, float], size: tuple[float, float]) -> int:
        return self.add_node(
            "PrimitiveStringMultiline",
            pos,
            size,
            title=title,
            widgets=[text],
            widgets_named={"value": text},
            inputs=[{"name": "value", "type": "STRING", "widget": {"name": "value"}, "link": None}],
            outputs=[{"name": "STRING", "type": "STRING", "links": []}],
            color=("#232", "#353"),
        )

    def add_float(self, title: str, value: float, pos: tuple[float, float]) -> int:
        return self.add_node(
            "PrimitiveFloat",
            pos,
            (240, 80),
            title=title,
            widgets=[value],
            widgets_named={"value": value},
            inputs=[{"name": "value", "type": "FLOAT", "widget": {"name": "value"}, "link": None}],
            outputs=[{"name": "FLOAT", "type": "FLOAT", "links": []}],
            color=("#232", "#353"),
        )

    def add_bool(self, title: str, value: bool, pos: tuple[float, float]) -> int:
        return self.add_node(
            "PrimitiveBoolean",
            pos,
            (240, 80),
            title=title,
            widgets=[value],
            widgets_named={"value": value},
            inputs=[{"name": "value", "type": "BOOLEAN", "widget": {"name": "value"}, "link": None}],
            outputs=[{"name": "BOOLEAN", "type": "BOOLEAN", "links": []}],
            color=("#232", "#353"),
        )

    def add_seed(self, pos: tuple[float, float]) -> int:
        return self.add_node(
            "SeedNode",
            pos,
            (270, 90),
            title="Seed",
            widgets=[0, "randomize"],
            widgets_named={"seed": 0, "control_after_generate": "randomize"},
            inputs=[{"name": "seed", "type": "INT", "widget": {"name": "seed"}, "link": None}],
            outputs=[{"name": "seed", "type": "INT", "links": []}],
        )

    def graph(self, groups: list[dict], *, scale: float, offset: list[float]) -> dict:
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
                "ds": {"scale": scale, "offset": offset},
                "frontendVersion": "1.61.21",
            },
            "version": 0.4,
        }


def build_music() -> dict:
    b = Builder()
    b.add_note(
        "Instructions",
        "MiniMax Music 3: write a structured Caption and Lyrics, set duration, then queue.\n"
        "Caption uses Global Metadata, Vocal Details, and Arrangement.\n"
        "Lyrics use [Intro] [Verse] [Chorus] [Bridge] [Outro]. Use [Instrumental] for no vocals.\n"
        "Groups talk through KJ Get/Set. Mastering is optional: Normalize and Limit start disabled.\n"
        "Models: diffusion_models/minimax, text_encoders, vae/minimax_music3_dav.safetensors.",
        (40, -280),
        (620, 220),
    )
    caption = b.add_text("Caption", MUSIC_CAPTION, (50, 40), (540, 280))
    lyrics = b.add_text("Lyrics", MUSIC_LYRICS, (50, 350), (540, 200))
    duration = b.add_float("Max duration (seconds)", 60.0, (50, 580))
    seed = b.add_seed((320, 575))
    set_caption = b.add_set("caption", "STRING", (640, 40))
    set_lyrics = b.add_set("lyrics", "STRING", (640, 120))
    set_duration = b.add_set("max_duration", "FLOAT", (640, 200))
    set_seed = b.add_set("seed", "INT", (640, 280))
    b.add_link(caption, 0, set_caption, 0, "STRING")
    b.add_link(lyrics, 0, set_lyrics, 0, "STRING")
    b.add_link(duration, 0, set_duration, 0, "FLOAT")
    b.add_link(seed, 0, set_seed, 0, "INT")

    unet = b.add_node(
        "UNETLoader",
        (50, 900),
        (480, 90),
        title="Load MiniMax Music 3 DiT",
        widgets=[MUSIC_UNET, "default"],
        widgets_named={"unet_name": MUSIC_UNET, "weight_dtype": "default"},
        inputs=[
            {"name": "unet_name", "type": "COMBO", "widget": {"name": "unet_name"}, "link": None},
            {"name": "weight_dtype", "type": "COMBO", "widget": {"name": "weight_dtype"}, "link": None},
        ],
        outputs=[{"name": "MODEL", "type": "MODEL", "links": []}],
    )
    clip = b.add_node(
        "CLIPLoader",
        (50, 1020),
        (480, 120),
        title="Load MiniMax Music 3 text encoder",
        widgets=[MUSIC_CLIP, "minimax", "default"],
        widgets_named={"clip_name": MUSIC_CLIP, "type": "minimax", "device": "default"},
        inputs=[
            {"name": "clip_name", "type": "COMBO", "widget": {"name": "clip_name"}, "link": None},
            {"name": "type", "type": "COMBO", "widget": {"name": "type"}, "link": None},
            {"name": "device", "type": "COMBO", "widget": {"name": "device"}, "link": None},
        ],
        outputs=[{"name": "CLIP", "type": "CLIP", "links": []}],
    )
    vae = b.add_node(
        "VAELoader",
        (50, 1170),
        (480, 70),
        title="Load MiniMax Music 3 VAE",
        widgets=[MUSIC_VAE],
        widgets_named={"vae_name": MUSIC_VAE},
        inputs=[{"name": "vae_name", "type": "COMBO", "widget": {"name": "vae_name"}, "link": None}],
        outputs=[{"name": "VAE", "type": "VAE", "links": []}],
    )
    set_model = b.add_set("model", "MODEL", (640, 900))
    set_clip = b.add_set("clip", "CLIP", (640, 980))
    set_vae = b.add_set("vae", "VAE", (640, 1060))
    b.add_link(unet, 0, set_model, 0, "MODEL")
    b.add_link(clip, 0, set_clip, 0, "CLIP")
    b.add_link(vae, 0, set_vae, 0, "VAE")

    get_clip = b.add_get("clip", "CLIP", (1020, 40))
    get_caption = b.add_get("caption", "STRING", (1020, 120))
    get_lyrics = b.add_get("lyrics", "STRING", (1020, 200))
    get_seed_enc = b.add_get("seed", "INT", (1020, 280))
    get_duration = b.add_get("max_duration", "FLOAT", (1020, 360))
    encode = b.add_node(
        "MiniMaxMusic3TextEncode",
        (1280, 40),
        (460, 360),
        title="Encode caption and lyrics",
        widgets=["", "", 0, "fixed", 60.0, 1.7, 50],
        widgets_named={
            "caption": "",
            "lyrics": "",
            "seed": 0,
            "control_after_generate": "fixed",
            "max_duration": 60.0,
            "cfg_scale": 1.7,
            "top_k": 50,
        },
        inputs=[
            {"name": "clip", "type": "CLIP", "link": None},
            {"name": "caption", "type": "STRING", "widget": {"name": "caption"}, "link": None},
            {"name": "lyrics", "type": "STRING", "widget": {"name": "lyrics"}, "link": None},
            {"name": "seed", "type": "INT", "widget": {"name": "seed"}, "link": None},
            {"name": "max_duration", "type": "FLOAT", "widget": {"name": "max_duration"}, "link": None},
            {"name": "cfg_scale", "type": "FLOAT", "widget": {"name": "cfg_scale"}, "link": None},
            {"name": "top_k", "type": "INT", "widget": {"name": "top_k"}, "link": None},
        ],
        outputs=[
            {"name": "CONDITIONING", "type": "CONDITIONING", "links": []},
            {"name": "seconds", "type": "FLOAT", "links": []},
        ],
    )
    zero = b.add_node(
        "ConditioningZeroOut",
        (1280, 430),
        (240, 40),
        title="Zero negative",
        inputs=[{"name": "conditioning", "type": "CONDITIONING", "link": None}],
        outputs=[{"name": "CONDITIONING", "type": "CONDITIONING", "links": []}],
    )
    latent = b.add_node(
        "EmptyMiniMaxMusic3LatentAudio",
        (1280, 500),
        (320, 90),
        title="Empty music latent",
        widgets=[60.0, 1],
        widgets_named={"seconds": 60.0, "batch_size": 1},
        inputs=[
            {"name": "seconds", "type": "FLOAT", "widget": {"name": "seconds"}, "link": None},
            {"name": "batch_size", "type": "INT", "widget": {"name": "batch_size"}, "link": None},
        ],
        outputs=[{"name": "LATENT", "type": "LATENT", "links": []}],
    )
    get_model = b.add_get("model", "MODEL", (1020, 620))
    get_seed_sample = b.add_get("seed", "INT", (1020, 700))
    sampler = b.add_node(
        "KSampler",
        (1280, 620),
        (320, 280),
        title="Sample music",
        widgets=[0, "fixed", 30, 1.7, "euler", "simple", 1.0],
        widgets_named={
            "seed": 0,
            "control_after_generate": "fixed",
            "steps": 30,
            "cfg": 1.7,
            "sampler_name": "euler",
            "scheduler": "simple",
            "denoise": 1.0,
        },
        inputs=[
            {"name": "model", "type": "MODEL", "link": None},
            {"name": "seed", "type": "INT", "widget": {"name": "seed"}, "link": None},
            {"name": "steps", "type": "INT", "widget": {"name": "steps"}, "link": None},
            {"name": "cfg", "type": "FLOAT", "widget": {"name": "cfg"}, "link": None},
            {"name": "sampler_name", "type": "COMBO", "widget": {"name": "sampler_name"}, "link": None},
            {"name": "scheduler", "type": "COMBO", "widget": {"name": "scheduler"}, "link": None},
            {"name": "positive", "type": "CONDITIONING", "link": None},
            {"name": "negative", "type": "CONDITIONING", "link": None},
            {"name": "latent_image", "type": "LATENT", "link": None},
            {"name": "denoise", "type": "FLOAT", "widget": {"name": "denoise"}, "link": None},
        ],
        outputs=[{"name": "LATENT", "type": "LATENT", "links": []}],
    )
    get_vae = b.add_get("vae", "VAE", (1640, 620))
    decode = b.add_node(
        "VAEDecodeAudioTiled",
        (1640, 700),
        (280, 110),
        title="Decode audio (tiled)",
        widgets=[1536, 64],
        widgets_named={"tile_size": 1536, "overlap": 64},
        inputs=[
            {"name": "samples", "type": "LATENT", "link": None},
            {"name": "vae", "type": "VAE", "link": None},
            {"name": "tile_size", "type": "INT", "widget": {"name": "tile_size"}, "link": None},
            {"name": "overlap", "type": "INT", "widget": {"name": "overlap"}, "link": None},
        ],
        outputs=[{"name": "AUDIO", "type": "AUDIO", "links": []}],
    )
    set_generated = b.add_set("generated_audio", "AUDIO", (1960, 700))
    b.add_link(get_clip, 0, encode, 0, "CLIP")
    b.add_link(get_caption, 0, encode, 1, "STRING")
    b.add_link(get_lyrics, 0, encode, 2, "STRING")
    b.add_link(get_seed_enc, 0, encode, 3, "INT")
    b.add_link(get_duration, 0, encode, 4, "FLOAT")
    b.add_link(encode, 0, zero, 0, "CONDITIONING")
    b.add_link(encode, 1, latent, 0, "FLOAT")
    b.add_link(get_model, 0, sampler, 0, "MODEL")
    b.add_link(get_seed_sample, 0, sampler, 1, "INT")
    b.add_link(encode, 0, sampler, 6, "CONDITIONING")
    b.add_link(zero, 0, sampler, 7, "CONDITIONING")
    b.add_link(latent, 0, sampler, 8, "LATENT")
    b.add_link(sampler, 0, decode, 0, "LATENT")
    b.add_link(get_vae, 0, decode, 1, "VAE")
    b.add_link(decode, 0, set_generated, 0, "AUDIO")

    get_generated = b.add_get("generated_audio", "AUDIO", (2200, 40))
    normalize = b.add_node(
        "ArtsyStages_NormalizeAudio",
        (2460, 40),
        (300, 180),
        title="Normalize (optional)",
        properties=artsy_props("ArtsyStages_NormalizeAudio"),
        widgets=[False, "peak", -1.0, 24.0, 24.0],
        widgets_named={
            "enabled": False,
            "mode": "peak",
            "target_db": -1.0,
            "max_boost_db": 24.0,
            "max_cut_db": 24.0,
        },
        inputs=[{"name": "audio", "type": "AUDIO", "link": None}],
        outputs=[
            {"name": "audio", "type": "AUDIO", "links": []},
            {"name": "applied_gain_db", "type": "FLOAT", "links": []},
        ],
        color=("#223", "#335"),
    )
    limit = b.add_node(
        "ArtsyStages_LimitAudio",
        (2460, 250),
        (300, 130),
        title="Limit (optional)",
        properties=artsy_props("ArtsyStages_LimitAudio"),
        widgets=[False, -1.0, 0.0],
        widgets_named={"enabled": False, "ceiling_db": -1.0, "lookahead_ms": 0.0},
        inputs=[{"name": "audio", "type": "AUDIO", "link": None}],
        outputs=[{"name": "audio", "type": "AUDIO", "links": []}],
        color=("#223", "#335"),
    )
    measure = b.add_node(
        "ArtsyStages_MeasureAudioLevels",
        (2460, 410),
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
    set_final = b.add_set("final_audio", "AUDIO", (2800, 410))
    b.add_link(get_generated, 0, normalize, 0, "AUDIO")
    b.add_link(normalize, 0, limit, 0, "AUDIO")
    b.add_link(limit, 0, measure, 0, "AUDIO")
    b.add_link(measure, 0, set_final, 0, "AUDIO")

    get_final = b.add_get("final_audio", "AUDIO", (2200, 620))
    preview = b.add_node(
        "PreviewAudio",
        (2460, 620),
        (320, 120),
        title="Preview",
        inputs=[{"name": "audio", "type": "AUDIO", "link": None}],
        outputs=[{"name": "audio", "type": "AUDIO", "links": []}],
    )
    save = b.add_node(
        "SaveAudioAdvanced",
        (2460, 780),
        (420, 140),
        title="Save music",
        widgets=["audio/music/minimax_music_3", "flac"],
        widgets_named={"filename_prefix": "audio/music/minimax_music_3", "format": "flac"},
        inputs=[
            {"name": "audio", "type": "AUDIO", "link": None},
            {"name": "filename_prefix", "type": "STRING", "widget": {"name": "filename_prefix"}, "link": None},
            {"name": "format", "type": "COMFY_DYNAMICCOMBO_V3", "widget": {"name": "format"}, "link": None},
        ],
        outputs=[{"name": "audio", "type": "AUDIO", "links": []}],
    )
    b.add_link(get_final, 0, preview, 0, "AUDIO")
    b.add_link(get_final, 0, save, 0, "AUDIO")

    groups = [
        {"id": 1, "title": "Prompt", "bounding": [20, 0, 880, 720], "color": "#3f789e", "flags": {}},
        {"id": 2, "title": "Model", "bounding": [20, 840, 880, 460], "color": "#3f789e", "flags": {}},
        {"id": 3, "title": "Generate", "bounding": [980, 0, 1240, 960], "color": "#3f789e", "flags": {}},
        {"id": 4, "title": "Master", "bounding": [2160, 0, 900, 540], "color": "#3f789e", "flags": {}},
        {"id": 5, "title": "Preview and save", "bounding": [2160, 580, 900, 400], "color": "#3f789e", "flags": {}},
    ]
    return b.graph(groups, scale=0.7, offset=[80, 320])


def build_sfx() -> dict:
    b = Builder()
    b.add_note(
        "Instructions",
        "Stable Audio 3 Small SFX: describe the sound, set duration, then queue.\n"
        "Keep prompts concrete: source, material, space, and how the sound evolves.\n"
        "Default length is 7 seconds. Max length for Small SFX is 120 seconds.\n"
        "Sampler defaults match the distilled checkpoint: 8 steps, CFG 1, lcm / simple.\n"
        "Checkpoint: models/checkpoints/audio/stable_audio_3_small_sfx.safetensors\n"
        "Text encoder: models/text_encoders/t5gemma_b_b_ul2.safetensors",
        (40, -280),
        (640, 230),
    )
    prompt = b.add_text("SFX prompt", SFX_PROMPT, (50, 40), (540, 220))
    duration = b.add_float("Duration (seconds)", 7.0, (50, 290))
    seed = b.add_seed((320, 285))
    set_prompt = b.add_set("sfx_prompt", "STRING", (640, 40))
    set_duration = b.add_set("duration", "FLOAT", (640, 120))
    set_seed = b.add_set("seed", "INT", (640, 200))
    b.add_link(prompt, 0, set_prompt, 0, "STRING")
    b.add_link(duration, 0, set_duration, 0, "FLOAT")
    b.add_link(seed, 0, set_seed, 0, "INT")

    ckpt = b.add_node(
        "CheckpointLoaderSimple",
        (50, 620),
        (480, 100),
        title="Load Stable Audio 3 Small SFX",
        widgets=[SFX_CKPT],
        widgets_named={"ckpt_name": SFX_CKPT},
        inputs=[{"name": "ckpt_name", "type": "COMBO", "widget": {"name": "ckpt_name"}, "link": None}],
        outputs=[
            {"name": "MODEL", "type": "MODEL", "links": []},
            {"name": "CLIP", "type": "CLIP", "links": []},
            {"name": "VAE", "type": "VAE", "links": []},
        ],
    )
    clip = b.add_node(
        "CLIPLoader",
        (50, 750),
        (480, 120),
        title="Load Stable Audio 3 text encoder",
        widgets=[SFX_CLIP, "stable_audio", "default"],
        widgets_named={"clip_name": SFX_CLIP, "type": "stable_audio", "device": "default"},
        inputs=[
            {"name": "clip_name", "type": "COMBO", "widget": {"name": "clip_name"}, "link": None},
            {"name": "type", "type": "COMBO", "widget": {"name": "type"}, "link": None},
            {"name": "device", "type": "COMBO", "widget": {"name": "device"}, "link": None},
        ],
        outputs=[{"name": "CLIP", "type": "CLIP", "links": []}],
    )
    set_model = b.add_set("model", "MODEL", (640, 620))
    set_clip = b.add_set("clip", "CLIP", (640, 700))
    set_vae = b.add_set("vae", "VAE", (640, 780))
    b.add_link(ckpt, 0, set_model, 0, "MODEL")
    b.add_link(clip, 0, set_clip, 0, "CLIP")
    b.add_link(ckpt, 2, set_vae, 0, "VAE")

    get_clip = b.add_get("clip", "CLIP", (1020, 40))
    get_prompt = b.add_get("sfx_prompt", "STRING", (1020, 120))
    encode = b.add_node(
        "CLIPTextEncode",
        (1280, 40),
        (420, 180),
        title="Encode SFX prompt",
        widgets=[""],
        widgets_named={"text": ""},
        inputs=[
            {"name": "text", "type": "STRING", "widget": {"name": "text"}, "link": None},
            {"name": "clip", "type": "CLIP", "link": None},
        ],
        outputs=[{"name": "CONDITIONING", "type": "CONDITIONING", "links": []}],
        color=("#232", "#353"),
    )
    zero = b.add_node(
        "ConditioningZeroOut",
        (1280, 250),
        (240, 40),
        title="Zero negative",
        inputs=[{"name": "conditioning", "type": "CONDITIONING", "link": None}],
        outputs=[{"name": "CONDITIONING", "type": "CONDITIONING", "links": []}],
    )
    get_duration = b.add_get("duration", "FLOAT", (1020, 340))
    latent = b.add_node(
        "EmptyLatentAudio",
        (1280, 330),
        (320, 90),
        title="Empty SFX latent",
        widgets=[7.0, 1],
        widgets_named={"seconds": 7.0, "batch_size": 1},
        inputs=[
            {"name": "seconds", "type": "FLOAT", "widget": {"name": "seconds"}, "link": None},
            {"name": "batch_size", "type": "INT", "widget": {"name": "batch_size"}, "link": None},
        ],
        outputs=[{"name": "LATENT", "type": "LATENT", "links": []}],
    )
    get_model = b.add_get("model", "MODEL", (1020, 460))
    get_seed = b.add_get("seed", "INT", (1020, 540))
    sampler = b.add_node(
        "KSampler",
        (1280, 450),
        (320, 280),
        title="Sample SFX",
        widgets=[0, "fixed", 8, 1.0, "lcm", "simple", 1.0],
        widgets_named={
            "seed": 0,
            "control_after_generate": "fixed",
            "steps": 8,
            "cfg": 1.0,
            "sampler_name": "lcm",
            "scheduler": "simple",
            "denoise": 1.0,
        },
        inputs=[
            {"name": "model", "type": "MODEL", "link": None},
            {"name": "seed", "type": "INT", "widget": {"name": "seed"}, "link": None},
            {"name": "steps", "type": "INT", "widget": {"name": "steps"}, "link": None},
            {"name": "cfg", "type": "FLOAT", "widget": {"name": "cfg"}, "link": None},
            {"name": "sampler_name", "type": "COMBO", "widget": {"name": "sampler_name"}, "link": None},
            {"name": "scheduler", "type": "COMBO", "widget": {"name": "scheduler"}, "link": None},
            {"name": "positive", "type": "CONDITIONING", "link": None},
            {"name": "negative", "type": "CONDITIONING", "link": None},
            {"name": "latent_image", "type": "LATENT", "link": None},
            {"name": "denoise", "type": "FLOAT", "widget": {"name": "denoise"}, "link": None},
        ],
        outputs=[{"name": "LATENT", "type": "LATENT", "links": []}],
    )
    get_vae = b.add_get("vae", "VAE", (1640, 450))
    decode = b.add_node(
        "VAEDecodeAudio",
        (1640, 530),
        (240, 70),
        title="Decode audio",
        inputs=[
            {"name": "samples", "type": "LATENT", "link": None},
            {"name": "vae", "type": "VAE", "link": None},
        ],
        outputs=[{"name": "AUDIO", "type": "AUDIO", "links": []}],
    )
    set_generated = b.add_set("generated_audio", "AUDIO", (1920, 530))
    b.add_link(get_prompt, 0, encode, 0, "STRING")
    b.add_link(get_clip, 0, encode, 1, "CLIP")
    b.add_link(encode, 0, zero, 0, "CONDITIONING")
    b.add_link(get_duration, 0, latent, 0, "FLOAT")
    b.add_link(get_model, 0, sampler, 0, "MODEL")
    b.add_link(get_seed, 0, sampler, 1, "INT")
    b.add_link(encode, 0, sampler, 6, "CONDITIONING")
    b.add_link(zero, 0, sampler, 7, "CONDITIONING")
    b.add_link(latent, 0, sampler, 8, "LATENT")
    b.add_link(sampler, 0, decode, 0, "LATENT")
    b.add_link(get_vae, 0, decode, 1, "VAE")
    b.add_link(decode, 0, set_generated, 0, "AUDIO")

    get_generated = b.add_get("generated_audio", "AUDIO", (2160, 40))
    measure = b.add_node(
        "ArtsyStages_MeasureAudioLevels",
        (2420, 40),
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
        (2420, 160),
        (300, 130),
        title="Limit (optional)",
        properties=artsy_props("ArtsyStages_LimitAudio"),
        widgets=[False, -1.0, 0.0],
        widgets_named={"enabled": False, "ceiling_db": -1.0, "lookahead_ms": 0.0},
        inputs=[{"name": "audio", "type": "AUDIO", "link": None}],
        outputs=[{"name": "audio", "type": "AUDIO", "links": []}],
        color=("#223", "#335"),
    )
    set_final = b.add_set("final_audio", "AUDIO", (2760, 160))
    b.add_link(get_generated, 0, measure, 0, "AUDIO")
    b.add_link(measure, 0, limit, 0, "AUDIO")
    b.add_link(limit, 0, set_final, 0, "AUDIO")

    get_final = b.add_get("final_audio", "AUDIO", (2160, 400))
    preview = b.add_node(
        "PreviewAudio",
        (2420, 400),
        (320, 120),
        title="Preview",
        inputs=[{"name": "audio", "type": "AUDIO", "link": None}],
        outputs=[{"name": "audio", "type": "AUDIO", "links": []}],
    )
    save = b.add_node(
        "SaveAudioAdvanced",
        (2420, 560),
        (420, 140),
        title="Save SFX",
        widgets=["audio/sfx/stable_audio_3", "flac"],
        widgets_named={"filename_prefix": "audio/sfx/stable_audio_3", "format": "flac"},
        inputs=[
            {"name": "audio", "type": "AUDIO", "link": None},
            {"name": "filename_prefix", "type": "STRING", "widget": {"name": "filename_prefix"}, "link": None},
            {"name": "format", "type": "COMFY_DYNAMICCOMBO_V3", "widget": {"name": "format"}, "link": None},
        ],
        outputs=[{"name": "audio", "type": "AUDIO", "links": []}],
    )
    b.add_link(get_final, 0, preview, 0, "AUDIO")
    b.add_link(get_final, 0, save, 0, "AUDIO")

    groups = [
        {"id": 1, "title": "Prompt", "bounding": [20, 0, 880, 440], "color": "#3f789e", "flags": {}},
        {"id": 2, "title": "Model", "bounding": [20, 560, 880, 380], "color": "#3f789e", "flags": {}},
        {"id": 3, "title": "Generate", "bounding": [980, 0, 1200, 800], "color": "#3f789e", "flags": {}},
        {"id": 4, "title": "Master", "bounding": [2120, 0, 900, 320], "color": "#3f789e", "flags": {}},
        {"id": 5, "title": "Preview and save", "bounding": [2120, 360, 900, 400], "color": "#3f789e", "flags": {}},
    ]
    return b.graph(groups, scale=0.75, offset=[80, 320])


def build_cinematic() -> dict:
    b = Builder()
    b.add_note(
        "Instructions",
        "YuE2 cinematic score: write Style and structure tags, keep ABC planning on, then queue.\n"
        "Style holds mood, tempo, orchestra or electronic color, and sparse or no drums.\n"
        "Lyrics are section tags only. Start from [instrumental] and do not add sung words.\n"
        "Instrumental LoRA is on CLIP. Two Steps From Hell LoRAs start at 0; raise them for epic trailer color.\n"
        "Groups talk through KJ Get/Set. Mastering is optional: Normalize and Limit start disabled.",
        (40, -280),
        (700, 220),
    )
    style = b.add_text("Style", CINEMATIC_STYLE, (50, 40), (560, 220))
    lyrics = b.add_text("Lyrics", CINEMATIC_LYRICS, (50, 290), (560, 180))
    duration = b.add_float("Max duration (seconds)", 60.0, (50, 500))
    seed = b.add_seed((320, 495))
    abc_on = b.add_bool("ABC planning", True, (50, 610))
    set_style = b.add_set("style", "STRING", (660, 40))
    set_lyrics = b.add_set("lyrics", "STRING", (660, 120))
    set_duration = b.add_set("max_duration", "FLOAT", (660, 200))
    set_seed = b.add_set("seed", "INT", (660, 280))
    set_abc_on = b.add_set("abc_planning", "BOOLEAN", (660, 360))
    b.add_link(style, 0, set_style, 0, "STRING")
    b.add_link(lyrics, 0, set_lyrics, 0, "STRING")
    b.add_link(duration, 0, set_duration, 0, "FLOAT")
    b.add_link(seed, 0, set_seed, 0, "INT")
    b.add_link(abc_on, 0, set_abc_on, 0, "BOOLEAN")

    b.add_note(
        "LoRA notes",
        "Instrumental LoRA: CLIP 1.0, MODEL 0.\n"
        "Optional epic trailer: TSFH AR CLIP ~0.5, TSFH NAR MODEL ~0.375.\n"
        "Leave TSFH at 0 for moody underscore without heavy trailer drums.",
        (50, 940),
        (560, 120),
    )
    ckpt = b.add_node(
        "CheckpointLoaderSimple",
        (50, 1090),
        (520, 100),
        title="Load YuE2",
        widgets=[YUE2_CKPT],
        widgets_named={"ckpt_name": YUE2_CKPT},
        inputs=[{"name": "ckpt_name", "type": "COMBO", "widget": {"name": "ckpt_name"}, "link": None}],
        outputs=[
            {"name": "MODEL", "type": "MODEL", "links": []},
            {"name": "CLIP", "type": "CLIP", "links": []},
            {"name": "VAE", "type": "VAE", "links": []},
        ],
    )
    lora_inst = b.add_node(
        "LoraLoader",
        (50, 1220),
        (520, 140),
        title="Instrumental LoRA (CLIP)",
        widgets=[YUE2_LORA_INST, 0.0, 1.0],
        widgets_named={"lora_name": YUE2_LORA_INST, "strength_model": 0.0, "strength_clip": 1.0},
        inputs=[
            {"name": "model", "type": "MODEL", "link": None},
            {"name": "clip", "type": "CLIP", "link": None},
            {"name": "lora_name", "type": "COMBO", "widget": {"name": "lora_name"}, "link": None},
            {"name": "strength_model", "type": "FLOAT", "widget": {"name": "strength_model"}, "link": None},
            {"name": "strength_clip", "type": "FLOAT", "widget": {"name": "strength_clip"}, "link": None},
        ],
        outputs=[
            {"name": "MODEL", "type": "MODEL", "links": []},
            {"name": "CLIP", "type": "CLIP", "links": []},
        ],
    )
    lora_ar = b.add_node(
        "LoraLoader",
        (50, 1390),
        (520, 140),
        title="TSFH AR LoRA (optional CLIP)",
        widgets=[YUE2_LORA_TSFH_AR, 0.0, 0.0],
        widgets_named={"lora_name": YUE2_LORA_TSFH_AR, "strength_model": 0.0, "strength_clip": 0.0},
        inputs=[
            {"name": "model", "type": "MODEL", "link": None},
            {"name": "clip", "type": "CLIP", "link": None},
            {"name": "lora_name", "type": "COMBO", "widget": {"name": "lora_name"}, "link": None},
            {"name": "strength_model", "type": "FLOAT", "widget": {"name": "strength_model"}, "link": None},
            {"name": "strength_clip", "type": "FLOAT", "widget": {"name": "strength_clip"}, "link": None},
        ],
        outputs=[
            {"name": "MODEL", "type": "MODEL", "links": []},
            {"name": "CLIP", "type": "CLIP", "links": []},
        ],
    )
    lora_nar = b.add_node(
        "LoraLoaderModelOnly",
        (50, 1560),
        (520, 100),
        title="TSFH NAR LoRA (optional MODEL)",
        widgets=[YUE2_LORA_TSFH_NAR, 0.0],
        widgets_named={"lora_name": YUE2_LORA_TSFH_NAR, "strength_model": 0.0},
        inputs=[
            {"name": "model", "type": "MODEL", "link": None},
            {"name": "lora_name", "type": "COMBO", "widget": {"name": "lora_name"}, "link": None},
            {"name": "strength_model", "type": "FLOAT", "widget": {"name": "strength_model"}, "link": None},
        ],
        outputs=[{"name": "MODEL", "type": "MODEL", "links": []}],
    )
    set_model = b.add_set("model", "MODEL", (660, 1090))
    set_clip = b.add_set("clip", "CLIP", (660, 1170))
    set_vae = b.add_set("vae", "VAE", (660, 1250))
    b.add_link(ckpt, 0, lora_inst, 0, "MODEL")
    b.add_link(ckpt, 1, lora_inst, 1, "CLIP")
    b.add_link(lora_inst, 0, lora_ar, 0, "MODEL")
    b.add_link(lora_inst, 1, lora_ar, 1, "CLIP")
    b.add_link(lora_ar, 0, lora_nar, 0, "MODEL")
    b.add_link(lora_nar, 0, set_model, 0, "MODEL")
    b.add_link(lora_ar, 1, set_clip, 0, "CLIP")
    b.add_link(ckpt, 2, set_vae, 0, "VAE")

    get_clip_abc = b.add_get("clip", "CLIP", (1040, 40))
    get_style_abc = b.add_get("style", "STRING", (1040, 120))
    get_lyrics_abc = b.add_get("lyrics", "STRING", (1040, 200))
    get_seed_abc = b.add_get("seed", "INT", (1040, 280))
    abc = b.add_node(
        "YuE2GenerateABC",
        (1300, 40),
        (420, 420),
        title="Plan ABC score",
        widgets=["", "", 0, "fixed", "full", 8192, 0.7, 0.9, 30, 1.005, 100],
        widgets_named={
            "style": "",
            "lyrics": "",
            "seed": 0,
            "control_after_generate": "fixed",
            "mode": "full",
            "max_abc_tokens": 8192,
            "temperature": 0.7,
            "top_p": 0.9,
            "top_k": 30,
            "repetition_penalty": 1.005,
            "penalty_window": 100,
        },
        inputs=[
            {"name": "clip", "type": "CLIP", "link": None},
            {"name": "style", "type": "STRING", "widget": {"name": "style"}, "link": None},
            {"name": "lyrics", "type": "STRING", "widget": {"name": "lyrics"}, "link": None},
            {"name": "seed", "type": "INT", "widget": {"name": "seed"}, "link": None},
            {"name": "mode", "type": "COMBO", "widget": {"name": "mode"}, "link": None},
            {"name": "max_abc_tokens", "type": "INT", "widget": {"name": "max_abc_tokens"}, "link": None},
            {"name": "temperature", "type": "FLOAT", "widget": {"name": "temperature"}, "link": None},
            {"name": "top_p", "type": "FLOAT", "widget": {"name": "top_p"}, "link": None},
            {"name": "top_k", "type": "INT", "widget": {"name": "top_k"}, "link": None},
            {"name": "repetition_penalty", "type": "FLOAT", "widget": {"name": "repetition_penalty"}, "link": None},
            {"name": "penalty_window", "type": "INT", "widget": {"name": "penalty_window"}, "link": None},
        ],
        outputs=[{"name": "abc", "type": "STRING", "links": []}],
    )
    get_abc_on = b.add_get("abc_planning", "BOOLEAN", (1760, 40))
    empty_abc = b.add_node(
        "PrimitiveString",
        (1760, 120),
        (280, 70),
        title="Empty ABC",
        widgets=[""],
        widgets_named={"value": ""},
        inputs=[{"name": "value", "type": "STRING", "widget": {"name": "value"}, "link": None}],
        outputs=[{"name": "STRING", "type": "STRING", "links": []}],
    )
    abc_switch = b.add_node(
        "ComfySwitchNode",
        (1760, 220),
        (280, 110),
        title="ABC on/off",
        widgets=[True],
        widgets_named={"switch": True},
        inputs=[
            {"name": "switch", "type": "BOOLEAN", "widget": {"name": "switch"}, "link": None},
            {"name": "on_false", "type": "STRING", "link": None},
            {"name": "on_true", "type": "STRING", "link": None},
        ],
        outputs=[{"name": "output", "type": "STRING", "links": []}],
    )
    preview_abc = b.add_node(
        "PreviewAny",
        (1760, 360),
        (400, 280),
        title="Preview ABC",
        inputs=[{"name": "source", "type": "*", "link": None}],
        outputs=[{"name": "STRING", "type": "STRING", "links": []}],
    )
    get_clip_music = b.add_get("clip", "CLIP", (1040, 520))
    get_style_music = b.add_get("style", "STRING", (1040, 600))
    get_lyrics_music = b.add_get("lyrics", "STRING", (1040, 680))
    get_seed_music = b.add_get("seed", "INT", (1040, 760))
    get_duration = b.add_get("max_duration", "FLOAT", (1040, 840))
    generate = b.add_node(
        "YuE2GenerateMusic",
        (1300, 520),
        (420, 440),
        title="Generate music tokens",
        widgets=["", "", "", 0, "fixed", "full", 60.0, 1.0, 0.95, 100, 1.2, 1.0],
        widgets_named={
            "style": "",
            "lyrics": "",
            "abc": "",
            "seed": 0,
            "control_after_generate": "fixed",
            "mode": "full",
            "max_duration": 60.0,
            "temperature": 1.0,
            "top_p": 0.95,
            "top_k": 100,
            "repetition_penalty": 1.2,
            "cfg_scale": 1.0,
        },
        inputs=[
            {"name": "clip", "type": "CLIP", "link": None},
            {"name": "style", "type": "STRING", "widget": {"name": "style"}, "link": None},
            {"name": "lyrics", "type": "STRING", "widget": {"name": "lyrics"}, "link": None},
            {"name": "abc", "type": "STRING", "widget": {"name": "abc"}, "link": None},
            {"name": "seed", "type": "INT", "widget": {"name": "seed"}, "link": None},
            {"name": "mode", "type": "COMBO", "widget": {"name": "mode"}, "link": None},
            {"name": "max_duration", "type": "FLOAT", "widget": {"name": "max_duration"}, "link": None},
            {"name": "temperature", "type": "FLOAT", "widget": {"name": "temperature"}, "link": None},
            {"name": "top_p", "type": "FLOAT", "widget": {"name": "top_p"}, "link": None},
            {"name": "top_k", "type": "INT", "widget": {"name": "top_k"}, "link": None},
            {"name": "repetition_penalty", "type": "FLOAT", "widget": {"name": "repetition_penalty"}, "link": None},
            {"name": "cfg_scale", "type": "FLOAT", "widget": {"name": "cfg_scale"}, "link": None},
        ],
        outputs=[
            {"name": "CONDITIONING", "type": "CONDITIONING", "links": []},
            {"name": "seconds", "type": "FLOAT", "links": []},
        ],
    )
    zero = b.add_node(
        "ConditioningZeroOut",
        (1760, 680),
        (240, 40),
        title="Zero negative",
        inputs=[{"name": "conditioning", "type": "CONDITIONING", "link": None}],
        outputs=[{"name": "CONDITIONING", "type": "CONDITIONING", "links": []}],
    )
    preview_seconds = b.add_node(
        "PreviewAny",
        (1760, 750),
        (280, 90),
        title="Generated seconds",
        inputs=[{"name": "source", "type": "*", "link": None}],
        outputs=[{"name": "STRING", "type": "STRING", "links": []}],
    )
    latent = b.add_node(
        "EmptyYuE2LatentAudio",
        (1300, 1000),
        (280, 90),
        title="Empty YuE2 latent",
        widgets=[60.0, 1],
        widgets_named={"seconds": 60.0, "batch_size": 1},
        inputs=[
            {"name": "seconds", "type": "FLOAT", "widget": {"name": "seconds"}, "link": None},
            {"name": "batch_size", "type": "INT", "widget": {"name": "batch_size"}, "link": None},
        ],
        outputs=[{"name": "LATENT", "type": "LATENT", "links": []}],
    )
    get_model = b.add_get("model", "MODEL", (1040, 1000))
    get_seed_sample = b.add_get("seed", "INT", (1040, 1080))
    sampler = b.add_node(
        "KSampler",
        (1620, 1000),
        (320, 280),
        title="Sample score",
        widgets=[0, "fixed", 32, 1.0, "dpm_2", "sgm_uniform", 1.0],
        widgets_named={
            "seed": 0,
            "control_after_generate": "fixed",
            "steps": 32,
            "cfg": 1.0,
            "sampler_name": "dpm_2",
            "scheduler": "sgm_uniform",
            "denoise": 1.0,
        },
        inputs=[
            {"name": "model", "type": "MODEL", "link": None},
            {"name": "seed", "type": "INT", "widget": {"name": "seed"}, "link": None},
            {"name": "steps", "type": "INT", "widget": {"name": "steps"}, "link": None},
            {"name": "cfg", "type": "FLOAT", "widget": {"name": "cfg"}, "link": None},
            {"name": "sampler_name", "type": "COMBO", "widget": {"name": "sampler_name"}, "link": None},
            {"name": "scheduler", "type": "COMBO", "widget": {"name": "scheduler"}, "link": None},
            {"name": "positive", "type": "CONDITIONING", "link": None},
            {"name": "negative", "type": "CONDITIONING", "link": None},
            {"name": "latent_image", "type": "LATENT", "link": None},
            {"name": "denoise", "type": "FLOAT", "widget": {"name": "denoise"}, "link": None},
        ],
        outputs=[{"name": "LATENT", "type": "LATENT", "links": []}],
    )
    get_vae = b.add_get("vae", "VAE", (1980, 1000))
    decode = b.add_node(
        "VAEDecodeAudio",
        (1980, 1080),
        (240, 60),
        title="Decode audio",
        inputs=[
            {"name": "samples", "type": "LATENT", "link": None},
            {"name": "vae", "type": "VAE", "link": None},
        ],
        outputs=[{"name": "AUDIO", "type": "AUDIO", "links": []}],
    )
    set_generated = b.add_set("generated_audio", "AUDIO", (2260, 1080))
    b.add_link(get_clip_abc, 0, abc, 0, "CLIP")
    b.add_link(get_style_abc, 0, abc, 1, "STRING")
    b.add_link(get_lyrics_abc, 0, abc, 2, "STRING")
    b.add_link(get_seed_abc, 0, abc, 3, "INT")
    b.add_link(get_abc_on, 0, abc_switch, 0, "BOOLEAN")
    b.add_link(empty_abc, 0, abc_switch, 1, "STRING")
    b.add_link(abc, 0, abc_switch, 2, "STRING")
    b.add_link(abc_switch, 0, preview_abc, 0, "STRING")
    b.add_link(get_clip_music, 0, generate, 0, "CLIP")
    b.add_link(get_style_music, 0, generate, 1, "STRING")
    b.add_link(get_lyrics_music, 0, generate, 2, "STRING")
    b.add_link(preview_abc, 0, generate, 3, "STRING")
    b.add_link(get_seed_music, 0, generate, 4, "INT")
    b.add_link(get_duration, 0, generate, 6, "FLOAT")
    b.add_link(generate, 0, zero, 0, "CONDITIONING")
    b.add_link(generate, 1, preview_seconds, 0, "FLOAT")
    b.add_link(generate, 1, latent, 0, "FLOAT")
    b.add_link(get_model, 0, sampler, 0, "MODEL")
    b.add_link(get_seed_sample, 0, sampler, 1, "INT")
    b.add_link(generate, 0, sampler, 6, "CONDITIONING")
    b.add_link(zero, 0, sampler, 7, "CONDITIONING")
    b.add_link(latent, 0, sampler, 8, "LATENT")
    b.add_link(sampler, 0, decode, 0, "LATENT")
    b.add_link(get_vae, 0, decode, 1, "VAE")
    b.add_link(decode, 0, set_generated, 0, "AUDIO")

    get_generated = b.add_get("generated_audio", "AUDIO", (2620, 40))
    normalize = b.add_node(
        "ArtsyStages_NormalizeAudio",
        (2880, 40),
        (300, 180),
        title="Normalize (optional)",
        properties=artsy_props("ArtsyStages_NormalizeAudio"),
        widgets=[False, "peak", -1.0, 24.0, 24.0],
        widgets_named={
            "enabled": False,
            "mode": "peak",
            "target_db": -1.0,
            "max_boost_db": 24.0,
            "max_cut_db": 24.0,
        },
        inputs=[{"name": "audio", "type": "AUDIO", "link": None}],
        outputs=[
            {"name": "audio", "type": "AUDIO", "links": []},
            {"name": "applied_gain_db", "type": "FLOAT", "links": []},
        ],
        color=("#223", "#335"),
    )
    limit = b.add_node(
        "ArtsyStages_LimitAudio",
        (2880, 250),
        (300, 130),
        title="Limit (optional)",
        properties=artsy_props("ArtsyStages_LimitAudio"),
        widgets=[False, -1.0, 0.0],
        widgets_named={"enabled": False, "ceiling_db": -1.0, "lookahead_ms": 0.0},
        inputs=[{"name": "audio", "type": "AUDIO", "link": None}],
        outputs=[{"name": "audio", "type": "AUDIO", "links": []}],
        color=("#223", "#335"),
    )
    measure = b.add_node(
        "ArtsyStages_MeasureAudioLevels",
        (2880, 410),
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
    set_final = b.add_set("final_audio", "AUDIO", (3220, 410))
    b.add_link(get_generated, 0, normalize, 0, "AUDIO")
    b.add_link(normalize, 0, limit, 0, "AUDIO")
    b.add_link(limit, 0, measure, 0, "AUDIO")
    b.add_link(measure, 0, set_final, 0, "AUDIO")

    get_final = b.add_get("final_audio", "AUDIO", (2620, 620))
    preview = b.add_node(
        "PreviewAudio",
        (2880, 620),
        (320, 120),
        title="Preview",
        inputs=[{"name": "audio", "type": "AUDIO", "link": None}],
        outputs=[{"name": "audio", "type": "AUDIO", "links": []}],
    )
    save = b.add_node(
        "SaveAudioAdvanced",
        (2880, 780),
        (420, 140),
        title="Save cinematic score",
        widgets=["audio/music/cinematic_yue2", "flac"],
        widgets_named={"filename_prefix": "audio/music/cinematic_yue2", "format": "flac"},
        inputs=[
            {"name": "audio", "type": "AUDIO", "link": None},
            {"name": "filename_prefix", "type": "STRING", "widget": {"name": "filename_prefix"}, "link": None},
            {"name": "format", "type": "COMFY_DYNAMICCOMBO_V3", "widget": {"name": "format"}, "link": None},
        ],
        outputs=[{"name": "audio", "type": "AUDIO", "links": []}],
    )
    b.add_link(get_final, 0, preview, 0, "AUDIO")
    b.add_link(get_final, 0, save, 0, "AUDIO")

    groups = [
        {"id": 1, "title": "Prompt", "bounding": [20, 0, 920, 760], "color": "#3f789e", "flags": {}},
        {"id": 2, "title": "Model", "bounding": [20, 900, 920, 800], "color": "#3f789e", "flags": {}},
        {"id": 3, "title": "Generate", "bounding": [1000, 0, 1500, 1320], "color": "#3f789e", "flags": {}},
        {"id": 4, "title": "Master", "bounding": [2580, 0, 920, 540], "color": "#3f789e", "flags": {}},
        {"id": 5, "title": "Preview and save", "bounding": [2580, 580, 920, 400], "color": "#3f789e", "flags": {}},
    ]
    return b.graph(groups, scale=0.65, offset=[80, 320])


def validate(data: dict) -> None:
    nodes = {n["id"]: n for n in data["nodes"]}
    if data["last_node_id"] != max(nodes):
        raise ValueError("last_node_id mismatch")
    if data["last_link_id"] != max((link[0] for link in data["links"]), default=0):
        raise ValueError("last_link_id mismatch")
    for link_id, src, src_slot, dst, dst_slot, typ in data["links"]:
        src_node = nodes[src]
        dst_node = nodes[dst]
        if src_slot >= len(src_node["outputs"]):
            raise ValueError(f"link {link_id}: missing source slot")
        if dst_slot >= len(dst_node["inputs"]):
            raise ValueError(f"link {link_id}: missing dest slot")
        if dst_node["inputs"][dst_slot]["link"] != link_id:
            raise ValueError(f"link {link_id}: dest input not wired")
        if link_id not in (src_node["outputs"][src_slot].get("links") or []):
            raise ValueError(f"link {link_id}: source output not wired")
        if src_node["outputs"][src_slot]["type"] not in {typ, "*"}:
            raise ValueError(f"link {link_id}: source type mismatch")
        if dst_node["inputs"][dst_slot]["type"] not in {typ, "*"}:
            raise ValueError(f"link {link_id}: dest type mismatch")
        if src_node["type"] == "KSampler" or dst_node["type"] == "KSampler":
            expected = {
                0: "MODEL",
                1: "INT",
                6: "CONDITIONING",
                7: "CONDITIONING",
                8: "LATENT",
            }
            if dst_node["type"] == "KSampler" and expected.get(dst_slot) not in {None, typ}:
                raise ValueError(f"link {link_id}: KSampler slot {dst_slot} expected {expected.get(dst_slot)}")
        extra = {
            "YuE2GenerateABC": {0: "CLIP", 1: "STRING", 2: "STRING", 3: "INT"},
            "YuE2GenerateMusic": {0: "CLIP", 1: "STRING", 2: "STRING", 3: "STRING", 4: "INT", 6: "FLOAT"},
            "LoraLoader": {0: "MODEL", 1: "CLIP"},
            "LoraLoaderModelOnly": {0: "MODEL"},
            "ComfySwitchNode": {0: "BOOLEAN", 1: "STRING", 2: "STRING"},
        }
        if dst_node["type"] in extra:
            wanted = extra[dst_node["type"]].get(dst_slot)
            if wanted not in {None, typ}:
                raise ValueError(f"link {link_id}: {dst_node['type']} slot {dst_slot} expected {wanted}")


def main() -> None:
    music = build_music()
    cinematic = build_cinematic()
    sfx = build_sfx()
    validate(music)
    validate(cinematic)
    validate(sfx)
    MUSIC_OUT.write_text(json.dumps(music, indent=2), encoding="utf-8")
    CINEMATIC_OUT.write_text(json.dumps(cinematic, indent=2), encoding="utf-8")
    SFX_OUT.write_text(json.dumps(sfx, indent=2), encoding="utf-8")
    print(f"Wrote {MUSIC_OUT} ({len(music['nodes'])} nodes, {len(music['links'])} links)")
    print(f"Wrote {CINEMATIC_OUT} ({len(cinematic['nodes'])} nodes, {len(cinematic['links'])} links)")
    print(f"Wrote {SFX_OUT} ({len(sfx['nodes'])} nodes, {len(sfx['links'])} links)")


if __name__ == "__main__":
    main()
