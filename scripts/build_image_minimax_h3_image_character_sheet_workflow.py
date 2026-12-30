"""Build workflows/image/generate/gen_minimax_h3_image_manual_character_sheet.json."""

from __future__ import annotations

import importlib.util
import json
import uuid
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_PROMPT_PATH = ROOT / "nodes" / "artsy_stages" / "generic" / "character_sheet_prompt.py"
_PROMPT_SPEC = importlib.util.spec_from_file_location("character_sheet_prompt", _PROMPT_PATH)
if _PROMPT_SPEC is None or _PROMPT_SPEC.loader is None:
    raise ImportError(f"Cannot load {_PROMPT_PATH}")
_PROMPT_MOD = importlib.util.module_from_spec(_PROMPT_SPEC)
_PROMPT_SPEC.loader.exec_module(_PROMPT_MOD)
DEFAULT_ACCESSORIES = _PROMPT_MOD.DEFAULT_ACCESSORIES
DEFAULT_APPEARANCE = _PROMPT_MOD.DEFAULT_APPEARANCE
DEFAULT_CLOTHING = _PROMPT_MOD.DEFAULT_CLOTHING
DEFAULT_EXPRESSION_ANGLE = _PROMPT_MOD.DEFAULT_EXPRESSION_ANGLE
DEFAULT_EXPRESSION_FRONT = _PROMPT_MOD.DEFAULT_EXPRESSION_FRONT
DEFAULT_EXPRESSION_PROFILE = _PROMPT_MOD.DEFAULT_EXPRESSION_PROFILE
DEFAULT_FOOTWEAR = _PROMPT_MOD.DEFAULT_FOOTWEAR
DEFAULT_STYLE = _PROMPT_MOD.DEFAULT_STYLE

OUT = ROOT / "workflows" / "image" / "generate" / "gen_minimax_h3_image_manual_character_sheet.json"
WORKFLOW_ID = "gen_minimax_h3_image_manual_character_sheet"

VER = "0.49.3"
UE = {"widget_ue_connectable": {}, "version": "8.0.1", "input_ue_unconnectable": {}}
ARTSY = "aiartsy77/ComfyUI-ArtsyStages"

H3_UNET = r"minimax\minimax_h3_image_pruned_int8_convrot.safetensors"
H3_CLIP = "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors"
H3_VAE = "minimax_h3_image_vae_fp16.safetensors"

INSTRUCTIONS = (
    "Character sheet: square 2x3 grid, each panel 2:3. Output size stays 1:1.\n"
    "Fill Character Sheet Prompt. Footwear is always a field, even if a crop hides the shoes.\n"
    "unseen_parts: describe anything a reference does not show. overrides: replace hair color, a garment, etc.\n"
    "Picture 1-4 accept any reference image. Load them in order and set reference_mode to how many are filled.\n"
    "Use reference_notes to say what each picture is for, if that is not obvious.\n"
    "Review pauses so you can check face and outfit consistency before save. Continue or stop there.\n"
    "Save: gallery/character_sheets, datetime_seed. Sampler: euler / simple, 6 steps, CFG 1.\n"
    "Restart ComfyUI after pulling this pack so Character Sheet Prompt is available."
)

PANEL_MAP = (
    "Panel map\n"
    "Row 1: front portrait | three-quarter portrait | left profile\n"
    "Row 2: full body front | full body back | accessories flat-lay or footwear close-up\n"
    "Keep 1:1. 12 MP is about 3456x3456, roughly 1150x1730 per panel."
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

SHEET_WIDGETS = [
    "woman",
    "none",
    DEFAULT_APPEARANCE,
    DEFAULT_CLOTHING,
    DEFAULT_FOOTWEAR,
    DEFAULT_ACCESSORIES,
    DEFAULT_EXPRESSION_FRONT,
    DEFAULT_EXPRESSION_ANGLE,
    DEFAULT_EXPRESSION_PROFILE,
    "accessories",
    "",
    "",
    DEFAULT_STYLE,
    "",
    "",
    "",
]
SHEET_WIDGETS_NAMED = {
    "subject": "woman",
    "reference_mode": "none",
    "appearance": DEFAULT_APPEARANCE,
    "clothing": DEFAULT_CLOTHING,
    "footwear": DEFAULT_FOOTWEAR,
    "accessories": DEFAULT_ACCESSORIES,
    "expression_front": DEFAULT_EXPRESSION_FRONT,
    "expression_angle": DEFAULT_EXPRESSION_ANGLE,
    "expression_profile": DEFAULT_EXPRESSION_PROFILE,
    "sixth_panel": "accessories",
    "unseen_parts": "",
    "overrides": "",
    "style": DEFAULT_STYLE,
    "extra": "",
    "reference_notes": "",
    "override_prompt": "",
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


def kj_props(name: str, previous: str = "") -> dict:
    data = props(name, cnr="", aux="kijai/ComfyUI-KJNodes")
    if previous:
        data["previousName"] = previous
    return data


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

    def add_set(self, name: str, typ: str, pos: tuple[float, float], color: tuple[str, str] | None = None) -> int:
        return self.add_node(
            "SetNode",
            pos,
            (210, 60),
            title=f"Set_{name}",
            widgets=[name],
            widgets_named={"Constant": name},
            properties=kj_props("SetNode", previous=name),
            inputs=[{"name": typ, "type": typ, "link": None}],
            outputs=[{"name": typ, "type": typ, "links": None}],
            color=color,
            collapsed=True,
        )

    def add_get(self, name: str, typ: str, pos: tuple[float, float], color: tuple[str, str] | None = None) -> int:
        return self.add_node(
            "GetNode",
            pos,
            (210, 60),
            title=f"Get_{name}",
            widgets=[name],
            widgets_named={"Constant": name},
            properties=kj_props("GetNode"),
            inputs=[],
            outputs=[{"name": typ, "type": typ, "links": []}],
            color=color,
            collapsed=True,
        )

    def graph(self, groups: list[dict], *, scale: float = 0.7, offset: list[float] | None = None) -> dict:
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
                "ds": {"scale": scale, "offset": offset or [40, 80]},
                "frontendVersion": "1.61.21",
            },
            "version": 0.4,
        }


def h3_conditioning_inputs() -> list[dict]:
    return [
        {"name": "clip", "type": "CLIP", "link": None},
        {"name": "prompt", "type": "STRING", "widget": {"name": "prompt"}, "link": None},
        {"name": "width", "type": "INT", "widget": {"name": "width"}, "link": None},
        {"name": "height", "type": "INT", "widget": {"name": "height"}, "link": None},
        {"name": "vae", "shape": 7, "type": "VAE", "link": None},
        {"name": "images", "type": "COMFY_AUTOGROW_V3", "link": None},
        {"name": "images.image_0", "shape": 7, "type": "IMAGE", "link": None},
        {"name": "images.image_1", "shape": 7, "type": "IMAGE", "link": None},
        {"name": "images.image_2", "shape": 7, "type": "IMAGE", "link": None},
        {"name": "images.image_3", "shape": 7, "type": "IMAGE", "link": None},
        {"name": "images.image_4", "shape": 7, "type": "IMAGE", "link": None},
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
        inputs=deepcopy(SAVE_ADD_INPUTS),
        outputs=[{"name": "labels", "type": "SAVE_LABELS", "links": []}],
        color=("#223", "#335"),
        collapsed=True,
    )


def build() -> dict:
    b = Builder()
    b.add_note("Instructions", INSTRUCTIONS, (80, -520), (1100, 320))
    b.add_note("Panel map", PANEL_MAP, (1240, -520), (560, 200))
    sheet = b.add_node(
        "ArtsyStages_CharacterSheetPrompt",
        (80, 80),
        (720, 1180),
        title="Character Sheet Prompt",
        widgets=SHEET_WIDGETS,
        widgets_named=SHEET_WIDGETS_NAMED,
        properties=artsy_props("ArtsyStages_CharacterSheetPrompt"),
        inputs=[
            {"name": "reference_notes", "shape": 7, "type": "STRING", "widget": {"name": "reference_notes"}, "link": None},
            {"name": "override_prompt", "shape": 7, "type": "STRING", "widget": {"name": "override_prompt"}, "link": None},
        ],
        outputs=[{"name": "prompt", "type": "STRING", "links": []}],
        color=("#232", "#353"),
    )
    assembled = b.add_node(
        "ShowText|pysssss",
        (80, 1320),
        (720, 220),
        title="Assembled prompt",
        widgets=[""],
        widgets_named={"text_undefined": ""},
        properties=props("ShowText|pysssss", cnr="comfyui-custom-scripts"),
        inputs=[{"name": "text", "type": "STRING", "link": None}],
        outputs=[{"name": "STRING", "shape": 6, "type": "STRING", "links": None}],
    )
    seed = b.add_node(
        "SeedNode",
        (880, 80),
        (270, 90),
        title="Seed",
        widgets=[0, "randomize"],
        widgets_named={"seed": 0, "control_after_generate": "randomize"},
        inputs=[{"name": "seed", "type": "INT", "widget": {"name": "seed"}, "link": None}],
        outputs=[{"name": "seed", "type": "INT", "links": []}],
        color=("#2a363b", "#3f5159"),
    )
    set_seed = b.add_set("seed", "INT", (880, 230), color=("#1b4669", "#29699c"))
    project = b.add_text("Project (optional)", "", (880, 360), (300, 100))
    set_project = b.add_set("project", "STRING", (880, 520))
    resolution = b.add_node(
        "ArtsyStages_BaseResolution",
        (880, 640),
        (320, 310),
        title="Output size",
        widgets=["", "megapixels", 2048, 2048, 1, 12, "1:1", 12, "32"],
        widgets_named={
            "resolution_ui": "",
            "mode": "megapixels",
            "width": 2048,
            "height": 2048,
            "upscale_by": 1,
            "megapixels": 12,
            "ratio": "1:1",
            "upscale_megapixels": 12,
            "multiple": "32",
        },
        properties=artsy_props("ArtsyStages_BaseResolution"),
        outputs=[
            {"name": "width", "type": "INT", "links": []},
            {"name": "height", "type": "INT", "links": []},
            {"name": "upscale_by", "type": "FLOAT", "links": None},
        ],
        color=("#222", "#000"),
    )
    set_width = b.add_set("width", "INT", (880, 1010))
    set_height = b.add_set("height", "INT", (1140, 1010))
    loras = b.add_node(
        "ArtsyStages_ManualImageLoras",
        (880, 1130),
        (440, 470),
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
    set_loras = b.add_set("loras", "LORA_STACK", (880, 1660), color=("#323", "#535"))
    set_prompt = b.add_set("prompt", "STRING", (1140, 1660))
    set_lora_summary = b.add_set("lora_summary", "STRING", (880, 1780))

    ref_nodes: list[int] = []
    set_pics: list[int] = []
    for index, x in enumerate((100, 460, 820, 1180), start=1):
        ref_nodes.append(
            b.add_node(
                "LoadImage",
                (x, 2140),
                (280, 340),
                title=f"Picture {index}",
                widgets=["", "image"],
                widgets_named={"image": "", "upload": "image"},
                outputs=[
                    {"name": "IMAGE", "type": "IMAGE", "links": []},
                    {"name": "MASK", "type": "MASK", "links": None},
                ],
            )
        )
        set_pics.append(b.add_set(f"picture_{index}", "IMAGE", (x, 2540), color=("#2a363b", "#3f5159")))

    unet = b.add_node(
        "UNETLoader",
        (1760, 80),
        (440, 100),
        title="Load H3 Image DiT",
        widgets=[H3_UNET, "default"],
        widgets_named={"unet_name": H3_UNET, "weight_dtype": "default"},
        outputs=[{"name": "MODEL", "type": "MODEL", "links": []}],
    )
    sigma = b.add_node(
        "MiniMaxH3SigmaShift",
        (1760, 260),
        (300, 100),
        widgets=[12, 3],
        widgets_named={"shift_video": 12, "shift_audio": 3},
        properties=props("MiniMaxH3SigmaShift"),
        inputs=[{"name": "model", "type": "MODEL", "link": None}],
        outputs=[{"name": "MODEL", "type": "MODEL", "links": []}],
    )
    clip = b.add_node(
        "CLIPLoader",
        (1760, 440),
        (440, 120),
        title="Load H3 CLIP",
        widgets=[H3_CLIP, "minimax", "default"],
        widgets_named={"clip_name": H3_CLIP, "type": "minimax", "device": "default"},
        outputs=[{"name": "CLIP", "type": "CLIP", "links": []}],
    )
    vae = b.add_node(
        "VAELoader",
        (1760, 640),
        (340, 80),
        title="Load H3 VAE",
        widgets=[H3_VAE],
        widgets_named={"vae_name": H3_VAE},
        outputs=[{"name": "VAE", "type": "VAE", "links": []}],
    )
    set_vae = b.add_set("vae", "VAE", (1760, 780))
    get_loras = b.add_get("loras", "LORA_STACK", (1760, 900), color=("#323", "#535"))
    apply_loras = b.add_node(
        "ArtsyStages_ApplyLoraStack",
        (1760, 1020),
        (340, 160),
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
    set_clip = b.add_set("clip", "CLIP", (1760, 1240))
    set_model = b.add_set("model", "MODEL", (1760, 1360))

    get_prompt_cond = b.add_get("prompt", "STRING", (2560, 80))
    get_width = b.add_get("width", "INT", (2560, 180))
    get_height = b.add_get("height", "INT", (2560, 280))
    get_clip = b.add_get("clip", "CLIP", (2560, 380))
    get_vae_cond = b.add_get("vae", "VAE", (2560, 480))
    get_pics = [
        b.add_get(f"picture_{index}", "IMAGE", (2560, 480 + index * 100), color=("#2a363b", "#3f5159"))
        for index in range(1, 5)
    ]
    cond = b.add_node(
        "MiniMaxH3ImageConditioning",
        (2840, 80),
        (420, 340),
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
        (2840, 500),
        (300, 60),
        inputs=[{"name": "conditioning", "type": "CONDITIONING", "link": None}],
        outputs=[{"name": "CONDITIONING", "type": "CONDITIONING", "links": []}],
    )
    get_model = b.add_get("model", "MODEL", (3360, 80))
    get_seed_sample = b.add_get("seed", "INT", (3360, 180), color=("#1b4669", "#29699c"))
    sampler = b.add_node(
        "KSampler",
        (3360, 280),
        (340, 500),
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
    get_vae_decode = b.add_get("vae", "VAE", (3360, 840))
    decode = b.add_node(
        "VAEDecode",
        (3360, 960),
        (220, 60),
        inputs=[
            {"name": "samples", "type": "LATENT", "link": None},
            {"name": "vae", "type": "VAE", "link": None},
        ],
        outputs=[{"name": "IMAGE", "type": "IMAGE", "links": []}],
    )
    set_image = b.add_set("image", "IMAGE", (3360, 1100), color=("#2a363b", "#3f5159"))

    get_image = b.add_get("image", "IMAGE", (4000, 80), color=("#2a363b", "#3f5159"))
    review = b.add_node(
        "ArtsyStages_ReviewImage",
        (4000, 200),
        (540, 780),
        title="Review sheet",
        widgets=["pause", "(from input)", False, False, "image", ""],
        widgets_named={
            "mode": "pause",
            "loaded_image": "(from input)",
            "skip_pause": False,
            "compare": False,
            "upload": "image",
            "review_preview": "",
        },
        properties=artsy_props("ArtsyStages_ReviewImage"),
        inputs=[
            {"name": "image", "shape": 7, "type": "IMAGE", "link": None},
            {"name": "previous_image", "shape": 7, "type": "IMAGE", "link": None},
        ],
        outputs=[{"name": "image", "type": "IMAGE", "links": []}],
    )
    set_approved = b.add_set("image_approved", "IMAGE", (4000, 1040), color=("#2a363b", "#3f5159"))

    empty_labels = b.add_node(
        "ArtsyStages_EmptySaveLabels",
        (4780, 80),
        (260, 70),
        title="Empty save labels",
        properties=artsy_props("ArtsyStages_EmptySaveLabels"),
        outputs=[{"name": "labels", "type": "SAVE_LABELS", "links": []}],
        color=("#223", "#335"),
        collapsed=True,
    )
    save_model = _add_save_prop(b, "model", (4780, 190), widget_value="minimax_h3_image")
    save_workflow = _add_save_prop(b, "workflow_id", (4780, 300), widget_value=WORKFLOW_ID)
    save_seed = _add_save_prop(b, "seed", (4780, 410))
    save_prompt = _add_save_prop(b, "prompt", (4780, 520))
    save_project = _add_save_prop(b, "project", (4780, 630))
    save_loras = _add_save_prop(b, "loras", (4780, 740))
    get_seed_save = b.add_get("seed", "INT", (4780, 860), color=("#1b4669", "#29699c"))
    get_prompt_save = b.add_get("prompt", "STRING", (4780, 960))
    get_project_save = b.add_get("project", "STRING", (4780, 1060))
    get_lora_summary = b.add_get("lora_summary", "STRING", (4780, 1160))
    resolve_path = b.add_node(
        "ArtsyStages_ResolveManualImageSavePath",
        (5160, 80),
        (360, 300),
        title="Resolve save path",
        widgets=["minimax_h3_image", "custom", "character_sheets", True, True, "", "_", ""],
        widgets_named={
            "profile": "minimax_h3_image",
            "extra_subfolder": "custom",
            "custom_subfolder": "character_sheets",
            "include_datetime": True,
            "include_seed": True,
            "custom_name": "",
            "separator": "_",
            "root_override": "",
        },
        properties=artsy_props("ArtsyStages_ResolveManualImageSavePath"),
        inputs=[{"name": "seed", "shape": 7, "type": "INT", "link": None}],
        outputs=[
            {"name": "full_path", "type": "STRING", "links": []},
            {"name": "directory", "type": "STRING", "links": None},
            {"name": "filename", "type": "STRING", "links": None},
        ],
        color=("#223", "#335"),
    )
    get_approved = b.add_get("image_approved", "IMAGE", (5160, 440), color=("#2a363b", "#3f5159"))
    save = b.add_node(
        "ArtsyStages_SaveImage",
        (5160, 560),
        (380, 220),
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
    saved_path = b.add_node(
        "ShowText|pysssss",
        (5160, 840),
        (380, 140),
        title="Saved path",
        widgets=[""],
        widgets_named={"text_undefined": ""},
        properties=props("ShowText|pysssss", cnr="comfyui-custom-scripts"),
        inputs=[{"name": "text", "type": "STRING", "link": None}],
        outputs=[{"name": "STRING", "shape": 6, "type": "STRING", "links": None}],
    )

    b.add_link(sheet, 0, loras, 0, "STRING")
    b.add_link(loras, 2, assembled, 0, "STRING")
    b.add_link(loras, 2, set_prompt, 0, "STRING")
    b.add_link(loras, 0, set_loras, 0, "LORA_STACK")
    b.add_link(loras, 3, set_lora_summary, 0, "STRING")
    b.add_link(seed, 0, set_seed, 0, "INT")
    b.add_link(project, 0, set_project, 0, "STRING")
    b.add_link(resolution, 0, set_width, 0, "INT")
    b.add_link(resolution, 1, set_height, 0, "INT")
    for ref, setter in zip(ref_nodes, set_pics):
        b.add_link(ref, 0, setter, 0, "IMAGE")
    b.add_link(unet, 0, apply_loras, 0, "MODEL")
    b.add_link(clip, 0, apply_loras, 1, "CLIP")
    b.add_link(get_loras, 0, apply_loras, 2, "LORA_STACK")
    b.add_link(apply_loras, 0, sigma, 0, "MODEL")
    b.add_link(apply_loras, 1, set_clip, 0, "CLIP")
    b.add_link(sigma, 0, set_model, 0, "MODEL")
    b.add_link(vae, 0, set_vae, 0, "VAE")
    b.add_link(get_clip, 0, cond, 0, "CLIP")
    b.add_link(get_prompt_cond, 0, cond, 1, "STRING")
    b.add_link(get_width, 0, cond, 2, "INT")
    b.add_link(get_height, 0, cond, 3, "INT")
    b.add_link(get_vae_cond, 0, cond, 4, "VAE")
    for slot, getter in enumerate(get_pics, start=6):
        b.add_link(getter, 0, cond, slot, "IMAGE")
    b.add_link(cond, 0, zero, 0, "CONDITIONING")
    b.add_link(get_model, 0, sampler, 0, "MODEL")
    b.add_link(get_seed_sample, 0, sampler, 1, "INT")
    b.add_link(cond, 0, sampler, 2, "CONDITIONING")
    b.add_link(zero, 0, sampler, 3, "CONDITIONING")
    b.add_link(cond, 1, sampler, 4, "LATENT")
    b.add_link(sampler, 0, decode, 0, "LATENT")
    b.add_link(get_vae_decode, 0, decode, 1, "VAE")
    b.add_link(decode, 0, set_image, 0, "IMAGE")
    b.add_link(get_image, 0, review, 0, "IMAGE")
    b.add_link(review, 0, set_approved, 0, "IMAGE")
    b.add_link(empty_labels, 0, save_model, 2, "SAVE_LABELS")
    b.add_link(save_model, 0, save_workflow, 2, "SAVE_LABELS")
    b.add_link(save_workflow, 0, save_seed, 2, "SAVE_LABELS")
    b.add_link(get_seed_save, 0, save_seed, 4, "INT")
    b.add_link(save_seed, 0, save_prompt, 2, "SAVE_LABELS")
    b.add_link(get_prompt_save, 0, save_prompt, 3, "STRING")
    b.add_link(save_prompt, 0, save_project, 2, "SAVE_LABELS")
    b.add_link(get_project_save, 0, save_project, 3, "STRING")
    b.add_link(save_project, 0, save_loras, 2, "SAVE_LABELS")
    b.add_link(get_lora_summary, 0, save_loras, 3, "STRING")
    b.add_link(get_seed_save, 0, resolve_path, 0, "INT")
    b.add_link(get_approved, 0, save, 0, "IMAGE")
    b.add_link(resolve_path, 0, save, 1, "STRING")
    b.add_link(save_loras, 0, save, 2, "SAVE_LABELS")
    b.add_link(save, 1, saved_path, 0, "STRING")

    groups = [
        {"title": "Sheet prompt", "bounding": [40, 0, 1480, 1900], "color": "#3f789e", "font_size": 24},
        {"title": "References", "bounding": [40, 2060, 1480, 600], "color": "#3f789e", "font_size": 24},
        {"title": "Models & LoRAs", "bounding": [1680, 0, 620, 1480], "color": "#8A8", "font_size": 24},
        {"title": "Sample", "bounding": [2460, 0, 1320, 1220], "color": "#a1309b", "font_size": 24},
        {"title": "Review", "bounding": [3940, 0, 660, 1160], "color": "#3f789e", "font_size": 24},
        {"title": "Save", "bounding": [4720, 0, 880, 1280], "color": "#b58b2a", "font_size": 24},
    ]
    return b.graph(groups, scale=0.45, offset=[40, 120])


def main() -> None:
    data = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"Wrote {OUT} ({len(data['nodes'])} nodes, {len(data['links'])} links)")


if __name__ == "__main__":
    main()
