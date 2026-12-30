"""Build workflows/image/generate/gen_minimax_h3_image_manual.json — MiniMax H3 Image manual prompt T2I + optional references."""

from __future__ import annotations

import json
import uuid
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "workflows" / "image" / "generate" / "gen_minimax_h3_image_manual.json"

VER = "0.49.3"
UE = {"widget_ue_connectable": {}, "version": "8.0.1", "input_ue_unconnectable": {}}
ARTSY = "aiartsy77/ComfyUI-ArtsyStages"

H3_UNET = r"minimax\minimax_h3_image_pruned_int8_convrot.safetensors"
H3_CLIP = "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors"
H3_VAE = "minimax_h3_image_vae_fp16.safetensors"

DEFAULT_PROMPT = (
    "The image is a cheerful toy-packaging poster built around a handmade plush fox floating above "
    "a summer meadow, warm saturated palette, bright afternoon sun from the upper left. The fox is "
    "sewn from long-staple mohair-type plush in burnt sienna with cream muzzle and sock paws, "
    "floating with one foreleg raised holding felt daisies. Supporting plush props sit in the meadow; "
    "felted cream lettering across the top reads \"MINIMAX\" with \"H3\" beneath. All lettering is "
    "English only. The image contains no Chinese characters."
)

INSTRUCTIONS = (
    "MiniMax H3 Image: write a complete English description in Prompt, set resolution, queue.\n"
    "LoRAs: pick up to six files on Manual Image LoRAs; triggers from metadata and Extra append to the prompt.\n"
    "Text-to-image: leave reference Load Image nodes empty. With references: use Picture 1–4 and <Picture n> in the prompt.\n"
    "Save: profile minimax_h3_image — mode default (gallery root), project, or prompt. Use Resolve Manual Image Save Path for simpler naming.\n"
    "Override gallery root on Resolve Generic Save Path when needed. PNG embeds prompt and seed from the save chain.\n"
    "Sampler: euler / simple, 6 steps, CFG 1. Models: diffusion_models/minimax, text_encoders (minimax), vae."
)

LORA_WIDGETS = ["", 1.0, "", 1.0, "", 1.0, "", 1.0, "", 1.0, "", 1.0, ""]
LORA_WIDGETS_NAMED = {
    "lora_1": "",
    "weight_1": 1.0,
    "lora_2": "",
    "weight_2": 1.0,
    "lora_3": "",
    "weight_3": 1.0,
    "lora_4": "",
    "weight_4": 1.0,
    "lora_5": "",
    "weight_5": 1.0,
    "lora_6": "",
    "weight_6": 1.0,
    "extra": "",
}

SAVE_ADD_INPUTS = [
    {"name": "key", "type": "STRING", "widget": {"name": "key"}, "link": None},
    {"name": "value", "type": "STRING", "widget": {"name": "value"}, "link": None},
    {"name": "labels", "shape": 7, "type": "SAVE_LABELS", "link": None},
    {"name": "text", "shape": 7, "type": "STRING", "link": None},
    {"name": "integer", "shape": 7, "type": "INT", "link": None},
    {"name": "number", "shape": 7, "type": "FLOAT", "link": None},
    {"name": "flag", "shape": 7, "type": "BOOLEAN", "link": None},
]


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
    return props(name, cnr="", aux=ARTSY)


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
        while len(src_node["outputs"]) <= src_slot:
            src_node["outputs"].append({"name": "*", "type": typ, "links": []})
        out = src_node["outputs"][src_slot]
        out.setdefault("links", [])
        if out["links"] is None:
            out["links"] = []
        if self.lid not in out["links"]:
            out["links"].append(self.lid)
        dst_node = next(n for n in self.nodes if n["id"] == dst)
        while len(dst_node["inputs"]) <= dst_slot:
            dst_node["inputs"].append({"name": "*", "type": typ, "link": None})
        dst_node["inputs"][dst_slot]["link"] = self.lid
        dst_node["inputs"][dst_slot]["type"] = typ
        return self.lid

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

    def graph(self, groups: list[dict], *, scale: float = 0.85, offset: list[float] | None = None) -> dict:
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
                "ds": {"scale": scale, "offset": offset or [40, 40]},
                "frontendVersion": "1.61.21",
            },
            "version": 0.4,
        }


def h3_conditioning_inputs() -> list[dict]:
    return [
        {"name": "clip", "type": "CLIP", "link": None},
        {
            "name": "prompt",
            "type": "STRING",
            "widget": {"name": "prompt"},
            "link": None,
        },
        {
            "name": "width",
            "type": "INT",
            "widget": {"name": "width"},
            "link": None,
        },
        {
            "name": "height",
            "type": "INT",
            "widget": {"name": "height"},
            "link": None,
        },
        {"name": "vae", "shape": 7, "type": "VAE", "link": None},
        {"name": "images", "type": "COMFY_AUTOGROW_V3", "link": None},
        {"name": "images.image_0", "shape": 7, "type": "IMAGE", "link": None},
        {"name": "images.image_1", "shape": 7, "type": "IMAGE", "link": None},
        {"name": "images.image_2", "shape": 7, "type": "IMAGE", "link": None},
        {"name": "images.image_3", "shape": 7, "type": "IMAGE", "link": None},
    ]


def _add_save_prop(
    b: Builder,
    key: str,
    pos: tuple[float, float],
    *,
    widget_value: str = "",
    title: str | None = None,
) -> int:
    return b.add_node(
        "ArtsyStages_AddSaveProperty",
        pos,
        (300, 100),
        title=title or key,
        widgets=[key, widget_value],
        widgets_named={"key": key, "value": widget_value},
        properties=artsy_props("ArtsyStages_AddSaveProperty"),
        inputs=SAVE_ADD_INPUTS.copy(),
        outputs=[{"name": "labels", "type": "SAVE_LABELS", "links": []}],
        color=("#223", "#335"),
    )


def build() -> dict:
    b = Builder()
    b.add_note("Instructions", INSTRUCTIONS, (40, -320), (660, 260))
    prompt = b.add_text("Prompt", DEFAULT_PROMPT, (50, 40), (560, 320))
    seed = b.add_seed((50, 400))
    project = b.add_text("Project (optional)", "", (50, 510), (280, 90))
    resolution = b.add_node(
        "ArtsyStages_BaseResolution",
        (50, 630),
        (300, 298),
        title="Output size",
        widgets=["", "megapixels", 2048, 2048, 1, 4, "1:1", 1, "32"],
        widgets_named={
            "mode": "megapixels",
            "width": 2048,
            "height": 2048,
            "upscale_by": 1,
            "megapixels": 4,
            "ratio": "1:1",
            "upscale_megapixels": 1,
            "multiple": "32",
        },
        properties=artsy_props("ArtsyStages_BaseResolution"),
        outputs=[
            {"name": "width", "type": "INT", "links": []},
            {"name": "height", "type": "INT", "links": []},
            {"name": "upscale_by", "type": "FLOAT", "links": None},
        ],
    )
    loras = b.add_node(
        "ArtsyStages_ManualImageLoras",
        (360, 510),
        (420, 420),
        title="H3 Image LoRAs",
        widgets=LORA_WIDGETS,
        widgets_named=LORA_WIDGETS_NAMED,
        properties=artsy_props("ArtsyStages_ManualImageLoras"),
        inputs=[{"name": "prompt", "shape": 7, "type": "STRING", "link": None}],
        outputs=[
            {"name": "loras", "type": "LORA_STACK", "links": []},
            {"name": "triggers", "type": "STRING", "links": []},
            {"name": "prompt", "type": "STRING", "links": []},
            {"name": "summary", "type": "STRING", "links": []},
        ],
        color=("#323", "#535"),
    )
    ref_positions = [(50, 990), (320, 990), (50, 1170), (320, 1170)]
    ref_nodes: list[int] = []
    for i, pos in enumerate(ref_positions, start=1):
        ref_nodes.append(
            b.add_node(
                "LoadImage",
                pos,
                (240, 314),
                title=f"Picture {i} (optional)",
                widgets=["", "image"],
                widgets_named={"image": ""},
                outputs=[{"name": "IMAGE", "type": "IMAGE", "links": []}],
            )
        )

    unet = b.add_node(
        "UNETLoader",
        (700, 40),
        (420, 90),
        title="Load H3 Image DiT",
        widgets=[H3_UNET, "default"],
        widgets_named={"unet_name": H3_UNET, "weight_dtype": "default"},
        outputs=[{"name": "MODEL", "type": "MODEL", "links": []}],
    )
    sigma = b.add_node(
        "MiniMaxH3SigmaShift",
        (700, 160),
        (280, 90),
        widgets=[12, 3],
        widgets_named={"shift_video": 12, "shift_audio": 3},
        properties=props("MiniMaxH3SigmaShift"),
        inputs=[{"name": "model", "type": "MODEL", "link": None}],
        outputs=[{"name": "MODEL", "type": "MODEL", "links": []}],
    )
    clip = b.add_node(
        "CLIPLoader",
        (700, 280),
        (420, 110),
        title="Load H3 CLIP",
        widgets=[H3_CLIP, "minimax", "default"],
        widgets_named={"clip_name": H3_CLIP, "type": "minimax", "device": "default"},
        outputs=[{"name": "CLIP", "type": "CLIP", "links": []}],
    )
    vae = b.add_node(
        "VAELoader",
        (700, 420),
        (320, 70),
        title="Load H3 VAE",
        widgets=[H3_VAE],
        widgets_named={"vae_name": H3_VAE},
        outputs=[{"name": "VAE", "type": "VAE", "links": []}],
    )
    apply_loras = b.add_node(
        "ArtsyStages_ApplyLoraStack",
        (700, 520),
        (320, 150),
        title="Apply LoRA stack",
        widgets=["image", True],
        widgets_named={"stage": "image", "enabled": True},
        properties=artsy_props("ArtsyStages_ApplyLoraStack"),
        inputs=[
            {"name": "model", "type": "MODEL", "link": None},
            {"name": "clip", "type": "CLIP", "link": None},
            {"name": "loras", "type": "LORA_STACK", "link": None},
        ],
        outputs=[
            {"name": "model", "type": "MODEL", "links": []},
            {"name": "clip", "type": "CLIP", "links": []},
            {"name": "applied", "type": "STRING", "links": []},
            {"name": "missing", "type": "STRING", "links": []},
        ],
        color=("#323", "#535"),
    )
    cond = b.add_node(
        "MiniMaxH3ImageConditioning",
        (1180, 40),
        (400, 280),
        title="H3 conditioning",
        widgets=["", 0, 0],
        widgets_named={"prompt": "", "width": 0, "height": 0},
        properties=props("MiniMaxH3ImageConditioning"),
        inputs=h3_conditioning_inputs(),
        outputs=[
            {"name": "positive", "type": "CONDITIONING", "links": []},
            {"name": "LATENT", "type": "LATENT", "links": []},
        ],
    )
    zero = b.add_node(
        "ConditioningZeroOut",
        (1180, 360),
        (280, 50),
        inputs=[{"name": "conditioning", "type": "CONDITIONING", "link": None}],
        outputs=[{"name": "CONDITIONING", "type": "CONDITIONING", "links": []}],
    )
    sampler = b.add_node(
        "KSampler",
        (1620, 40),
        (330, 480),
        widgets=[0, "fixed", 6, 1.0, "euler", "simple", 1.0],
        widgets_named={
            "seed": 0,
            "control_after_generate": "fixed",
            "steps": 6,
            "cfg": 1.0,
            "sampler_name": "euler",
            "scheduler": "simple",
            "denoise": 1.0,
        },
        inputs=[
            {"name": "model", "type": "MODEL", "link": None},
            {"name": "seed", "type": "INT", "widget": {"name": "seed"}, "link": None},
            {"name": "positive", "type": "CONDITIONING", "link": None},
            {"name": "negative", "type": "CONDITIONING", "link": None},
            {"name": "latent_image", "type": "LATENT", "link": None},
        ],
        outputs=[{"name": "LATENT", "type": "LATENT", "links": []}],
    )
    decode = b.add_node(
        "VAEDecode",
        (2000, 40),
        (210, 46),
        inputs=[
            {"name": "samples", "type": "LATENT", "link": None},
            {"name": "vae", "type": "VAE", "link": None},
        ],
        outputs=[{"name": "IMAGE", "type": "IMAGE", "links": []}],
    )
    preview = b.add_node(
        "PreviewImage",
        (2000, 120),
        (320, 280),
        inputs=[{"name": "images", "type": "IMAGE", "link": None}],
        outputs=[],
    )
    empty_labels = b.add_node(
        "ArtsyStages_EmptySaveLabels",
        (2380, 420),
        (240, 60),
        title="Empty save labels",
        properties=artsy_props("ArtsyStages_EmptySaveLabels"),
        outputs=[{"name": "labels", "type": "SAVE_LABELS", "links": []}],
        color=("#223", "#335"),
    )
    save_model = _add_save_prop(b, "model", (2380, 510), widget_value="minimax_h3_image")
    save_seed = _add_save_prop(b, "seed", (2380, 630))
    save_prompt = _add_save_prop(b, "prompt", (2380, 750))
    save_project = _add_save_prop(b, "project", (2380, 870))
    save_loras = _add_save_prop(b, "loras", (2380, 990))
    resolve_path = b.add_node(
        "ArtsyStages_ResolveGenericSavePath",
        (2720, 420),
        (340, 210),
        title="Resolve save path",
        widgets=["minimax_h3_image", "default", "", "", ""],
        widgets_named={
            "profile": "minimax_h3_image",
            "mode": "default",
            "path": "",
            "filename": "",
            "root": "",
        },
        properties=artsy_props("ArtsyStages_ResolveGenericSavePath"),
        inputs=[{"name": "labels", "type": "SAVE_LABELS", "link": None}],
        outputs=[
            {"name": "full_path", "type": "STRING", "links": []},
            {"name": "directory", "type": "STRING", "links": []},
            {"name": "filename", "type": "STRING", "links": []},
        ],
        color=("#223", "#335"),
    )
    save = b.add_node(
        "ArtsyStages_SaveImage",
        (2720, 680),
        (360, 200),
        title="Save",
        widgets=["increment"],
        widgets_named={"on_conflict": "increment"},
        properties=artsy_props("ArtsyStages_SaveImage"),
        inputs=[
            {"name": "images", "type": "IMAGE", "link": None},
            {"name": "full_path", "type": "STRING", "link": None},
            {"name": "labels", "shape": 7, "type": "SAVE_LABELS", "link": None},
            {"name": "scene", "shape": 7, "type": "SCENE", "link": None},
        ],
        outputs=[
            {"name": "images", "type": "IMAGE", "links": []},
            {"name": "saved_path", "type": "STRING", "links": []},
        ],
        color=("#223", "#335"),
    )

    b.add_link(prompt, 0, loras, 0, "STRING")
    b.add_link(loras, 0, apply_loras, 2, "LORA_STACK")
    b.add_link(unet, 0, apply_loras, 0, "MODEL")
    b.add_link(clip, 0, apply_loras, 1, "CLIP")
    b.add_link(apply_loras, 0, sigma, 0, "MODEL")
    b.add_link(apply_loras, 1, cond, 0, "CLIP")
    b.add_link(loras, 2, cond, 1, "STRING")
    b.add_link(resolution, 0, cond, 2, "INT")
    b.add_link(resolution, 1, cond, 3, "INT")
    b.add_link(vae, 0, cond, 4, "VAE")
    for slot, ref in enumerate(ref_nodes, start=6):
        b.add_link(ref, 0, cond, slot, "IMAGE")
    b.add_link(cond, 0, zero, 0, "CONDITIONING")
    b.add_link(cond, 0, sampler, 2, "CONDITIONING")
    b.add_link(zero, 0, sampler, 3, "CONDITIONING")
    b.add_link(cond, 1, sampler, 4, "LATENT")
    b.add_link(seed, 0, sampler, 1, "INT")
    b.add_link(sampler, 0, decode, 0, "LATENT")
    b.add_link(vae, 0, decode, 1, "VAE")
    b.add_link(decode, 0, preview, 0, "IMAGE")
    b.add_link(decode, 0, save, 0, "IMAGE")
    b.add_link(empty_labels, 0, save_model, 2, "SAVE_LABELS")
    b.add_link(save_model, 0, save_seed, 2, "SAVE_LABELS")
    b.add_link(seed, 0, save_seed, 4, "INT")
    b.add_link(save_seed, 0, save_prompt, 2, "SAVE_LABELS")
    b.add_link(loras, 2, save_prompt, 3, "STRING")
    b.add_link(save_prompt, 0, save_project, 2, "SAVE_LABELS")
    b.add_link(project, 0, save_project, 3, "STRING")
    b.add_link(save_project, 0, save_loras, 2, "SAVE_LABELS")
    b.add_link(loras, 3, save_loras, 3, "STRING")
    b.add_link(save_loras, 0, resolve_path, 0, "SAVE_LABELS")
    b.add_link(resolve_path, 0, save, 1, "STRING")
    b.add_link(save_loras, 0, save, 2, "SAVE_LABELS")

    groups = [
        {
            "title": "Input",
            "bounding": [30, -20, 790, 1520],
            "color": "#3f789e",
            "font_size": 24,
        },
        {
            "title": "Models & LoRAs",
            "bounding": [680, 10, 460, 680],
            "color": "#8A8",
            "font_size": 24,
        },
        {
            "title": "Sample",
            "bounding": [1160, 10, 1180, 780],
            "color": "#a1309b",
            "font_size": 24,
        },
        {
            "title": "Save",
            "bounding": [2360, 380, 740, 540],
            "color": "#b58b2a",
            "font_size": 24,
        },
    ]
    return b.graph(groups)


def main() -> None:
    data = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"Wrote {OUT} ({len(data['nodes'])} nodes, {len(data['links'])} links)")


if __name__ == "__main__":
    main()