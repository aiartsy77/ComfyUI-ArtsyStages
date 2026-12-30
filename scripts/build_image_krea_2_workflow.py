"""Build workflows/image/generate/gen_krea_2_cards_face_upscale.json — Krea 2 card generate workflow."""

from __future__ import annotations

import json
import uuid
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "workflows" / "image" / "generate" / "gen_krea_2_cards_face_upscale.json"

VER = "0.49.3"
UE = {"widget_ue_connectable": {}, "version": "8.0.1", "input_ue_unconnectable": {}}
KREA_CKPT = "krea2/hyphoria_krea2_int8_convrot.safetensors"
KREA_CARD = "hyphoria_krea2.yaml"
KREA_NEGATIVE = ""
FACE_NEGATIVE = (
    "freckles, moles, blemishes, acne, pimples, spots, skin pores, rough skin, textured skin, "
    "wrinkles, scars, oily skin, indentations, "
    "blurry face, distorted features, extra eyes, watermark, text"
)
UPSCALE_MODEL = "4x_foolhardy_Remacri.pth"
SAMPLER_PROMPT = (
    "A waist-up digital illustration of a young woman standing in a sunlit studio, "
    "facing the camera with a calm expression. She has shoulder-length dark hair, "
    "warm brown eyes, and wears a simple cream blouse. Soft window light from the "
    "left, muted cream and slate colors, shallow depth of field."
)
FACE_PROMPT = (
    "Close-up portrait of a young woman looking toward the camera, with natural "
    "skin texture, warm brown eyes, and shoulder-length dark hair. Soft window "
    "light from the left on her face."
)
UPSCALE_PROMPT = (
    "A digital illustration with sharper textures and cleaner edges, consistent lighting and colors."
)
FACE_DETAILER_WIDGETS = [
    768,
    True,
    768,
    1,
    "fixed",
    8,
    3,
    "euler",
    "normal",
    0.12,
    5,
    True,
    False,
    0.5,
    10,
    3,
    "center-1",
    0,
    0.93,
    0,
    0.7,
    "False",
    10,
    "",
    1,
    False,
    20,
    False,
    False,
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

    def add_set(self, name: str, typ: str, pos: tuple[float, float]) -> int:
        return self.add_node(
            "SetNode",
            pos,
            (214, 60),
            title=f"Set_{name}",
            widgets=[name],
            widgets_named={"Constant": name},
            properties={
                "Node name for S&R": "SetNode",
                "aux_id": "kijai/ComfyUI-KJNodes",
                "previousName": name,
                "ue_properties": deepcopy(UE),
            },
            inputs=[{"name": typ, "type": typ, "link": None}],
            outputs=[{"name": "*", "type": "*", "links": None}],
            collapsed=True,
        )

    def add_get(self, name: str, typ: str, pos: tuple[float, float]) -> int:
        return self.add_node(
            "GetNode",
            pos,
            (214, 60),
            title=f"Get_{name}",
            widgets=[name],
            widgets_named={"Constant": name},
            properties={
                "Node name for S&R": "GetNode",
                "aux_id": "kijai/ComfyUI-KJNodes",
                "ue_properties": deepcopy(UE),
            },
            inputs=[],
            outputs=[{"name": typ, "type": typ, "links": []}],
            collapsed=True,
        )

    def add_text(self, title: str, text: str, pos: tuple[float, float]) -> int:
        return self.add_node(
            "PrimitiveStringMultiline",
            pos,
            (340, 140),
            title=title,
            widgets=[text],
            widgets_named={"value": text},
            inputs=[
                {
                    "name": "value",
                    "type": "STRING",
                    "widget": {"name": "value"},
                    "link": None,
                }
            ],
            outputs=[{"name": "STRING", "type": "STRING", "links": []}],
            color=("#2a363b", "#3f5159"),
        )

    def add_bool(self, title: str, value: bool, pos: tuple[float, float]) -> int:
        return self.add_node(
            "PrimitiveBoolean",
            pos,
            (240, 60),
            title=title,
            widgets=[value],
            widgets_named={"value": value},
            inputs=[
                {
                    "name": "value",
                    "type": "BOOLEAN",
                    "widget": {"name": "value"},
                    "link": None,
                }
            ],
            outputs=[{"name": "BOOLEAN", "type": "BOOLEAN", "links": []}],
            color=("#2a363b", "#3f5159"),
        )

    def add_encode(self, title: str, pos: tuple[float, float], color: tuple[str, str]) -> int:
        return self.add_node(
            "CLIPTextEncode",
            pos,
            (340, 100),
            title=title,
            inputs=[
                {"name": "text", "type": "STRING", "widget": {"name": "text"}, "link": None},
                {"name": "clip", "type": "CLIP", "link": None},
            ],
            outputs=[{"name": "CONDITIONING", "type": "CONDITIONING", "links": []}],
            widgets=[""],
            widgets_named={"text": ""},
            color=color,
        )

    def add_review(self, title: str, pos: tuple[float, float]) -> int:
        return self.add_node(
            "ArtsyStages_ReviewImage",
            pos,
            (360, 680),
            title=title,
            widgets=["pass", "(from input)", False, "image", ""],
            widgets_named={
                "mode": "pass",
                "loaded_image": "(from input)",
                "skip_pause": False,
                "upload": "image",
                "review_preview": "",
            },
            properties=props("ArtsyStages_ReviewImage", cnr="", aux="aiartsy77/ComfyUI-ArtsyStages"),
            inputs=[{"name": "image", "shape": 7, "type": "IMAGE", "link": None}],
            outputs=[{"name": "image", "type": "IMAGE", "links": []}],
            color=("#322", "#533"),
        )

    def build(self) -> dict:
        b = self
        navy = ("#2a363b", "#3f5159")
        sampler_c = ("#322", "#533")
        face_c = ("#432", "#653")
        up_c = ("#223", "#335")

        # --- Prompts / settings ---
        sampler_pos = b.add_text("Sampler Positive", SAMPLER_PROMPT, (-640, -300))
        sampler_neg = b.add_text("Sampler Negative", KREA_NEGATIVE, (-280, -300))
        face_pos = b.add_text("Face Positive", FACE_PROMPT, (-640, -140))
        face_neg = b.add_text("Face Negative", FACE_NEGATIVE, (-280, -140))
        upscale_pos = b.add_text("Upscale Positive", UPSCALE_PROMPT, (-640, 20))
        upscale_neg = b.add_text("Upscale Negative", KREA_NEGATIVE, (-280, 20))
        seed_node = b.add_node(
            "ArtsyStages_Seed",
            (-640, 200),
            (240, 82),
            widgets=[1],
            widgets_named={"seed": 1},
            properties=props("ArtsyStages_Seed", cnr="", aux="aiartsy77/ComfyUI-ArtsyStages"),
            outputs=[{"name": "seed", "type": "INT", "links": []}],
            color=navy,
        )
        resolution = b.add_node(
            "ArtsyStages_BaseResolution",
            (-380, 200),
            (340, 292),
            widgets=["pixels", 832, 1216, 1.4, 1.0, "2:3", 2.0, "32"],
            properties=props("ArtsyStages_BaseResolution", cnr="", aux="aiartsy77/ComfyUI-ArtsyStages"),
            outputs=[
                {"name": "width", "type": "INT", "links": []},
                {"name": "height", "type": "INT", "links": []},
                {"name": "upscale_by", "type": "FLOAT", "links": []},
            ],
            color=navy,
        )
        face_enabled = b.add_bool("Face Enabled", True, (-640, 480))
        upscale_enabled = b.add_bool("Upscale Enabled", True, (-380, 480))
        group_ctl = b.add_node(
            "Group Controller",
            (-640, 580),
            (420, 220),
            properties={
                "controls": [
                    {
                        "key": "Face detailer",
                        "label": "Face detailer",
                        "enabled": True,
                        "disableMode": "bypass",
                        "invert": False,
                    },
                    {
                        "key": "Pixel upscale",
                        "label": "Pixel upscale",
                        "enabled": True,
                        "disableMode": "bypass",
                        "invert": False,
                    },
                ],
                "ue_properties": deepcopy(UE),
            },
            inputs=[
                {"name": "Face detailer", "type": "BOOLEAN", "link": None},
                {"name": "Pixel upscale", "type": "BOOLEAN", "link": None},
                {"name": "↦ patch", "type": "SWITCHBOARD_PATCH", "link": None},
            ],
            outputs=[],
            color=("#323", "#535"),
        )

        set_sampler_prompt = b.add_set("sampler_prompt", "STRING", (80, -300))
        set_sampler_negative = b.add_set("sampler_negative", "STRING", (80, -240))
        set_face_prompt = b.add_set("face_prompt", "STRING", (80, -180))
        set_face_negative = b.add_set("face_negative", "STRING", (80, -120))
        set_upscale_prompt = b.add_set("upscale_prompt", "STRING", (80, -60))
        set_upscale_negative = b.add_set("upscale_negative", "STRING", (80, 0))
        set_seed = b.add_set("seed", "INT", (80, 60))
        set_width = b.add_set("width", "INT", (80, 120))
        set_height = b.add_set("height", "INT", (80, 180))
        set_face_enabled = b.add_set("face_enabled", "BOOLEAN", (80, 240))
        set_upscale_enabled = b.add_set("upscale_enabled", "BOOLEAN", (80, 300))
        select_card = b.add_node(
            "ArtsyStages_SelectCheckpointCard",
            (-640, 680),
            (340, 140),
            title="Select Checkpoint Card",
            widgets=["krea_2", KREA_CARD],
            widgets_named={"family": "krea_2", "card": KREA_CARD},
            properties=props("ArtsyStages_SelectCheckpointCard", cnr="", aux="aiartsy77/ComfyUI-ArtsyStages"),
            inputs=[
                {"name": "family", "type": "STRING", "widget": {"name": "family"}, "link": None},
                {"name": "card", "type": "STRING", "widget": {"name": "card"}, "link": None},
            ],
            outputs=[
                {"name": "card", "type": "CHECKPOINT_CARD", "links": []},
                {"name": "summary", "type": "STRING", "links": []},
            ],
        )
        override_card = b.add_node(
            "ArtsyStages_OverrideCheckpointSettings",
            (-280, 680),
            (340, 360),
            title="Override Checkpoint Settings",
            widgets=[False, "euler", False, "simple", False, 1.0, False, 8],
            widgets_named={
                "override_sampler": False,
                "sampler": "euler",
                "override_scheduler": False,
                "scheduler": "simple",
                "override_cfg": False,
                "cfg": 1.0,
                "override_steps": False,
                "steps": 8,
            },
            properties=props("ArtsyStages_OverrideCheckpointSettings", cnr="", aux="aiartsy77/ComfyUI-ArtsyStages"),
            inputs=[{"name": "card", "type": "CHECKPOINT_CARD", "link": None}],
            outputs=[
                {"name": "card", "type": "CHECKPOINT_CARD", "links": []},
                {"name": "steps", "type": "INT", "links": []},
                {"name": "cfg", "type": "FLOAT", "links": []},
                {"name": "sampler_name", "type": "STRING", "links": []},
                {"name": "scheduler", "type": "STRING", "links": []},
                {"name": "checkpoint", "type": "STRING", "links": []},
            ],
        )
        set_checkpoint_card = b.add_set("checkpoint_card", "CHECKPOINT_CARD", (80, 360))
        set_steps = b.add_set("steps", "INT", (80, 420))
        set_cfg = b.add_set("cfg", "FLOAT", (80, 480))
        set_sampler_name = b.add_set("sampler_name", "STRING", (80, 540))
        set_scheduler = b.add_set("scheduler", "STRING", (80, 600))
        set_checkpoint = b.add_set("checkpoint", "STRING", (80, 660))

        # --- Sampler ---
        get_checkpoint_card = b.add_get("checkpoint_card", "CHECKPOINT_CARD", (1400, -560))
        ckpt = b.add_node(
            "ArtsyStages_LoadCheckpointCard",
            (1400, -500),
            (380, 120),
            title="Load Checkpoint Card",
            properties=props("ArtsyStages_LoadCheckpointCard", cnr="", aux="aiartsy77/ComfyUI-ArtsyStages"),
            inputs=[{"name": "card", "type": "CHECKPOINT_CARD", "link": None}],
            outputs=[
                {"name": "model", "type": "MODEL", "links": []},
                {"name": "clip", "type": "CLIP", "links": []},
                {"name": "vae", "type": "VAE", "links": []},
                {"name": "checkpoint", "type": "STRING", "links": []},
            ],
            color=sampler_c,
        )
        get_sampler_prompt = b.add_get("sampler_prompt", "STRING", (1400, -380))
        get_sampler_negative = b.add_get("sampler_negative", "STRING", (1400, -320))
        get_seed_s = b.add_get("seed", "INT", (1400, -260))
        get_width = b.add_get("width", "INT", (1400, -200))
        get_height = b.add_get("height", "INT", (1400, -140))
        get_steps = b.add_get("steps", "INT", (1400, -80))
        get_cfg = b.add_get("cfg", "FLOAT", (1400, -20))
        get_sampler_name = b.add_get("sampler_name", "STRING", (1400, 40))
        get_scheduler = b.add_get("scheduler", "STRING", (1400, 100))
        sampler_name_bridge = b.add_node(
            "ArtsyStages_StringToSamplerName",
            (1640, 40),
            (240, 58),
            title="Sampler Name",
            inputs=[{"name": "sampler_name", "type": "STRING", "link": None}],
            outputs=[{"name": "sampler_name", "type": "COMBO", "links": []}],
            properties=props("ArtsyStages_StringToSamplerName", cnr="", aux="aiartsy77/ComfyUI-ArtsyStages"),
            color=sampler_c,
            collapsed=True,
        )
        scheduler_bridge = b.add_node(
            "ArtsyStages_StringToScheduler",
            (1640, 100),
            (240, 58),
            title="Scheduler",
            inputs=[{"name": "scheduler", "type": "STRING", "link": None}],
            outputs=[{"name": "scheduler", "type": "COMBO", "links": []}],
            properties=props("ArtsyStages_StringToScheduler", cnr="", aux="aiartsy77/ComfyUI-ArtsyStages"),
            color=sampler_c,
            collapsed=True,
        )
        enc_pos = b.add_encode("Sampler Positive Encode", (1640, -380), ("#232", "#353"))
        enc_neg = b.add_encode("Sampler Negative Encode", (1640, -260), sampler_c)
        latent = b.add_node(
            "EmptyLatentImage",
            (1640, -140),
            (280, 110),
            inputs=[
                {"name": "width", "type": "INT", "widget": {"name": "width"}, "link": None},
                {"name": "height", "type": "INT", "widget": {"name": "height"}, "link": None},
            ],
            widgets=[832, 1216, 1],
            outputs=[{"name": "LATENT", "type": "LATENT", "links": []}],
            color=sampler_c,
        )
        sampler = b.add_node(
            "KSampler",
            (2020, -500),
            (320, 474),
            title="Krea 2 Sampler",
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
            ],
            widgets=[0, "fixed", 8, 1.0, "er_sde", "beta", 1.0],
            outputs=[{"name": "LATENT", "type": "LATENT", "links": []}],
            color=sampler_c,
        )
        decode = b.add_node(
            "VAEDecode",
            (2380, -460),
            (210, 60),
            inputs=[
                {"name": "samples", "type": "LATENT", "link": None},
                {"name": "vae", "type": "VAE", "link": None},
            ],
            outputs=[{"name": "IMAGE", "type": "IMAGE", "links": []}],
            color=sampler_c,
        )
        set_model = b.add_set("model", "MODEL", (2380, -380))
        set_clip = b.add_set("clip", "CLIP", (2380, -320))
        set_vae = b.add_set("vae", "VAE", (2380, -260))
        set_sampler_image = b.add_set("sampler_image", "IMAGE", (2380, -200))

        # --- Face detailer ---
        get_reviewed_sampler = b.add_get("reviewed_sampler_image", "IMAGE", (1400, 620))
        get_model_f = b.add_get("model", "MODEL", (1400, 680))
        get_clip_f = b.add_get("clip", "CLIP", (1400, 740))
        get_vae_f = b.add_get("vae", "VAE", (1400, 800))
        get_seed_f = b.add_get("seed", "INT", (1400, 860))
        get_face_prompt = b.add_get("face_prompt", "STRING", (1400, 920))
        get_face_negative = b.add_get("face_negative", "STRING", (1400, 980))
        face_bbox = b.add_node(
            "UltralyticsDetectorProvider",
            (1640, 620),
            (320, 80),
            widgets=["bbox/face_yolov8m.pt"],
            outputs=[{"name": "BBOX_DETECTOR", "type": "BBOX_DETECTOR", "links": []}],
            properties=props("UltralyticsDetectorProvider", cnr="comfyui-impact-pack"),
            color=face_c,
        )
        face_sam = b.add_node(
            "SAMLoader",
            (1640, 720),
            (320, 82),
            widgets=["sam_vit_b_01ec64.pth", "AUTO"],
            outputs=[{"name": "SAM_MODEL", "type": "SAM_MODEL", "links": []}],
            properties=props("SAMLoader", cnr="comfyui-impact-pack"),
            color=face_c,
        )
        face_enc_pos = b.add_encode("Face Positive Encode", (1640, 830), face_c)
        face_enc_neg = b.add_encode("Face Negative Encode", (1640, 950), face_c)
        face_detail = b.add_node(
            "FaceDetailer",
            (2020, 620),
            (340, 960),
            inputs=[
                {"name": "image", "type": "IMAGE", "link": None},
                {"name": "model", "type": "MODEL", "link": None},
                {"name": "clip", "type": "CLIP", "link": None},
                {"name": "vae", "type": "VAE", "link": None},
                {"name": "seed", "type": "INT", "widget": {"name": "seed"}, "link": None},
                {"name": "steps", "type": "INT", "widget": {"name": "steps"}, "link": None},
                {"name": "positive", "type": "CONDITIONING", "link": None},
                {"name": "negative", "type": "CONDITIONING", "link": None},
                {"name": "denoise", "type": "FLOAT", "widget": {"name": "denoise"}, "link": None},
                {"name": "bbox_detector", "type": "BBOX_DETECTOR", "link": None},
                {"name": "sam_model_opt", "shape": 7, "type": "SAM_MODEL", "link": None},
                {"name": "segm_detector_opt", "shape": 7, "type": "SEGM_DETECTOR", "link": None},
                {"name": "detailer_hook", "shape": 7, "type": "DETAILER_HOOK", "link": None},
                {"name": "scheduler_func_opt", "shape": 7, "type": "SCHEDULER_FUNC", "link": None},
            ],
            widgets=FACE_DETAILER_WIDGETS,
            outputs=[{"name": "image", "type": "IMAGE", "links": []}],
            properties=props("FaceDetailer", cnr="comfyui-impact-pack"),
            color=face_c,
        )
        set_face_image = b.add_set("face_image", "IMAGE", (2680, 620))

        # --- Pixel upscale ---
        get_reviewed_face = b.add_get("reviewed_face_image", "IMAGE", (3420, 620))
        upscale_model = b.add_node(
            "UpscaleModelLoader",
            (3420, 700),
            (320, 60),
            widgets=[UPSCALE_MODEL],
            outputs=[{"name": "UPSCALE_MODEL", "type": "UPSCALE_MODEL", "links": []}],
            color=up_c,
        )
        pixel_upscale = b.add_node(
            "ImageUpscaleWithModel",
            (3780, 700),
            (320, 78),
            title="Pixel Upscale",
            inputs=[
                {"name": "upscale_model", "type": "UPSCALE_MODEL", "link": None},
                {"name": "image", "type": "IMAGE", "link": None},
            ],
            outputs=[{"name": "IMAGE", "type": "IMAGE", "links": []}],
            color=up_c,
        )
        set_final_image = b.add_set("final_image", "IMAGE", (4440, 700))

        # --- Review ---
        get_sampler_image = b.add_get("sampler_image", "IMAGE", (3280, -1200))
        review_sampler = b.add_review("Review Sampler", (3280, -1140))
        set_reviewed_sampler = b.add_set("reviewed_sampler_image", "IMAGE", (3280, -440))
        get_face_image = b.add_get("face_image", "IMAGE", (3680, -1200))
        review_face = b.add_review("Review Face", (3680, -1140))
        set_reviewed_face = b.add_set("reviewed_face_image", "IMAGE", (3680, -440))
        get_final_image = b.add_get("final_image", "IMAGE", (4080, -1200))
        review_final = b.add_review("Review Final", (4080, -1140))
        set_reviewed_final = b.add_set("reviewed_final_image", "IMAGE", (4080, -440))

        # --- Save ---
        get_seed_save = b.add_get("seed", "INT", (3360, -220))
        get_reviewed_final = b.add_get("reviewed_final_image", "IMAGE", (3360, -160))
        get_width_save = b.add_get("width", "INT", (3360, -100))
        get_height_save = b.add_get("height", "INT", (3360, -40))
        get_sampler_prompt_save = b.add_get("sampler_prompt", "STRING", (3360, 20))
        get_sampler_negative_save = b.add_get("sampler_negative", "STRING", (3360, 80))
        get_face_enabled_save = b.add_get("face_enabled", "BOOLEAN", (3360, 140))
        get_face_prompt_save = b.add_get("face_prompt", "STRING", (3360, 200))
        get_face_negative_save = b.add_get("face_negative", "STRING", (3360, 260))
        get_upscale_enabled_save = b.add_get("upscale_enabled", "BOOLEAN", (3360, 320))
        get_upscale_prompt_save = b.add_get("upscale_prompt", "STRING", (3360, 380))
        get_upscale_negative_save = b.add_get("upscale_negative", "STRING", (3360, 440))
        get_checkpoint_save = b.add_get("checkpoint", "STRING", (3360, 500))
        empty_labels = b.add_node(
            "ArtsyStages_EmptySaveLabels",
            (3600, -220),
            (240, 60),
            properties=props("ArtsyStages_EmptySaveLabels", cnr="", aux="aiartsy77/ComfyUI-ArtsyStages"),
            outputs=[{"name": "labels", "type": "SAVE_LABELS", "links": []}],
        )
        save_props = [
            ("model", "widget", "krea_2", None),
            ("checkpoint", "text", "", get_checkpoint_save),
            ("seed", "integer", "", get_seed_save),
            ("width", "integer", "", get_width_save),
            ("height", "integer", "", get_height_save),
            ("sampler_prompt", "text", "", get_sampler_prompt_save),
            ("sampler_negative", "text", "", get_sampler_negative_save),
            ("face_enabled", "flag", "", get_face_enabled_save),
            ("face_prompt", "text", "", get_face_prompt_save),
            ("face_negative", "text", "", get_face_negative_save),
            ("upscale_enabled", "flag", "", get_upscale_enabled_save),
            ("upscale_prompt", "text", "", get_upscale_prompt_save),
            ("upscale_negative", "text", "", get_upscale_negative_save),
            ("character", "text", "", None),
            ("character_lora", "text", "", None),
            ("style_lora", "text", "", None),
            ("style_prompt", "text", "", None),
        ]
        add_y = -150
        add_nodes: list[tuple[int, str, int | None]] = []
        for key, source, value, get_id in save_props:
            add_id = b.add_node(
                "ArtsyStages_AddSaveProperty",
                (3600, add_y),
                (300, 120),
                title=key,
                widgets=[key, value],
                widgets_named={"key": key, "value": value},
                properties=props("ArtsyStages_AddSaveProperty", cnr="", aux="aiartsy77/ComfyUI-ArtsyStages"),
                inputs=[
                    {"name": "key", "type": "STRING", "widget": {"name": "key"}, "link": None},
                    {"name": "value", "type": "STRING", "widget": {"name": "value"}, "link": None},
                    {"name": "labels", "shape": 7, "type": "SAVE_LABELS", "link": None},
                    {"name": "text", "shape": 7, "type": "STRING", "link": None},
                    {"name": "integer", "shape": 7, "type": "INT", "link": None},
                    {"name": "number", "shape": 7, "type": "FLOAT", "link": None},
                    {"name": "flag", "shape": 7, "type": "BOOLEAN", "link": None},
                ],
                outputs=[{"name": "labels", "type": "SAVE_LABELS", "links": []}],
                collapsed=True,
            )
            add_nodes.append((add_id, source, get_id))
            add_y += 70
        last_labels = add_nodes[-1][0]
        save_path = b.add_node(
            "ArtsyStages_ResolveGenericSavePath",
            (3940, -220),
            (320, 140),
            widgets=["krea2", "character", "{character}", "{tag}_{seed}", ""],
            widgets_named={
                "profile": "krea2",
                "mode": "character",
                "path": "{character}",
                "filename": "{tag}_{seed}",
                "root": "",
            },
            properties=props("ArtsyStages_ResolveGenericSavePath", cnr="", aux="aiartsy77/ComfyUI-ArtsyStages"),
            inputs=[
                {"name": "labels", "type": "SAVE_LABELS", "link": None},
                {"name": "profile", "type": "COMBO", "widget": {"name": "profile"}, "link": None},
                {"name": "mode", "type": "COMBO", "widget": {"name": "mode"}, "link": None},
                {"name": "path", "type": "STRING", "widget": {"name": "path"}, "link": None},
                {"name": "filename", "type": "STRING", "widget": {"name": "filename"}, "link": None},
                {"name": "root", "type": "STRING", "widget": {"name": "root"}, "link": None},
            ],
            outputs=[
                {"name": "full_path", "type": "STRING", "links": []},
                {"name": "directory", "type": "STRING", "links": []},
                {"name": "filename", "type": "STRING", "links": []},
            ],
        )
        save_image = b.add_node(
            "ArtsyStages_SaveImage",
            (4300, -220),
            (360, 220),
            widgets=["increment"],
            widgets_named={"on_conflict": "increment"},
            properties=props("ArtsyStages_SaveImage", cnr="", aux="aiartsy77/ComfyUI-ArtsyStages"),
            inputs=[
                {"name": "images", "type": "IMAGE", "link": None},
                {"name": "full_path", "type": "STRING", "link": None},
                {"name": "labels", "shape": 7, "type": "SAVE_LABELS", "link": None},
            ],
            outputs=[
                {"name": "images", "type": "IMAGE", "links": []},
                {"name": "saved_path", "type": "STRING", "links": []},
            ],
        )

        # Settings bus
        b.add_link(sampler_pos, 0, set_sampler_prompt, 0, "STRING")
        b.add_link(sampler_neg, 0, set_sampler_negative, 0, "STRING")
        b.add_link(face_pos, 0, set_face_prompt, 0, "STRING")
        b.add_link(face_neg, 0, set_face_negative, 0, "STRING")
        b.add_link(upscale_pos, 0, set_upscale_prompt, 0, "STRING")
        b.add_link(upscale_neg, 0, set_upscale_negative, 0, "STRING")
        b.add_link(seed_node, 0, set_seed, 0, "INT")
        b.add_link(resolution, 0, set_width, 0, "INT")
        b.add_link(resolution, 1, set_height, 0, "INT")
        b.add_link(face_enabled, 0, set_face_enabled, 0, "BOOLEAN")
        b.add_link(upscale_enabled, 0, set_upscale_enabled, 0, "BOOLEAN")
        b.add_link(face_enabled, 0, group_ctl, 0, "BOOLEAN")
        b.add_link(upscale_enabled, 0, group_ctl, 1, "BOOLEAN")
        b.add_link(select_card, 0, override_card, 0, "CHECKPOINT_CARD")
        b.add_link(override_card, 0, set_checkpoint_card, 0, "CHECKPOINT_CARD")
        b.add_link(override_card, 1, set_steps, 0, "INT")
        b.add_link(override_card, 2, set_cfg, 0, "FLOAT")
        b.add_link(override_card, 3, set_sampler_name, 0, "STRING")
        b.add_link(override_card, 4, set_scheduler, 0, "STRING")
        b.add_link(override_card, 5, set_checkpoint, 0, "STRING")

        # Sampler
        b.add_link(get_checkpoint_card, 0, ckpt, 0, "CHECKPOINT_CARD")
        b.add_link(ckpt, 0, sampler, 0, "MODEL")
        b.add_link(get_seed_s, 0, sampler, 1, "INT")
        b.add_link(get_steps, 0, sampler, 2, "INT")
        b.add_link(get_cfg, 0, sampler, 3, "FLOAT")
        b.add_link(get_sampler_name, 0, sampler_name_bridge, 0, "STRING")
        b.add_link(sampler_name_bridge, 0, sampler, 4, "COMBO")
        b.add_link(get_scheduler, 0, scheduler_bridge, 0, "STRING")
        b.add_link(scheduler_bridge, 0, sampler, 5, "COMBO")
        b.add_link(ckpt, 1, enc_pos, 1, "CLIP")
        b.add_link(ckpt, 1, enc_neg, 1, "CLIP")
        b.add_link(get_sampler_prompt, 0, enc_pos, 0, "STRING")
        b.add_link(get_sampler_negative, 0, enc_neg, 0, "STRING")
        b.add_link(enc_pos, 0, sampler, 6, "CONDITIONING")
        b.add_link(enc_neg, 0, sampler, 7, "CONDITIONING")
        b.add_link(get_width, 0, latent, 0, "INT")
        b.add_link(get_height, 0, latent, 1, "INT")
        b.add_link(latent, 0, sampler, 8, "LATENT")
        b.add_link(sampler, 0, decode, 0, "LATENT")
        b.add_link(ckpt, 2, decode, 1, "VAE")
        b.add_link(ckpt, 0, set_model, 0, "MODEL")
        b.add_link(ckpt, 1, set_clip, 0, "CLIP")
        b.add_link(ckpt, 2, set_vae, 0, "VAE")
        b.add_link(decode, 0, set_sampler_image, 0, "IMAGE")

        # Review sampler
        b.add_link(get_sampler_image, 0, review_sampler, 0, "IMAGE")
        b.add_link(review_sampler, 0, set_reviewed_sampler, 0, "IMAGE")

        # Face
        b.add_link(get_reviewed_sampler, 0, face_detail, 0, "IMAGE")
        b.add_link(get_model_f, 0, face_detail, 1, "MODEL")
        b.add_link(get_clip_f, 0, face_detail, 2, "CLIP")
        b.add_link(get_vae_f, 0, face_detail, 3, "VAE")
        b.add_link(get_seed_f, 0, face_detail, 4, "INT")
        b.add_link(get_clip_f, 0, face_enc_pos, 1, "CLIP")
        b.add_link(get_clip_f, 0, face_enc_neg, 1, "CLIP")
        b.add_link(get_face_prompt, 0, face_enc_pos, 0, "STRING")
        b.add_link(get_face_negative, 0, face_enc_neg, 0, "STRING")
        b.add_link(face_enc_pos, 0, face_detail, 6, "CONDITIONING")
        b.add_link(face_enc_neg, 0, face_detail, 7, "CONDITIONING")
        b.add_link(face_bbox, 0, face_detail, 9, "BBOX_DETECTOR")
        b.add_link(face_sam, 0, face_detail, 10, "SAM_MODEL")
        b.add_link(face_detail, 0, set_face_image, 0, "IMAGE")

        # Review face
        b.add_link(get_face_image, 0, review_face, 0, "IMAGE")
        b.add_link(review_face, 0, set_reviewed_face, 0, "IMAGE")

        # Upscale
        b.add_link(upscale_model, 0, pixel_upscale, 0, "UPSCALE_MODEL")
        b.add_link(get_reviewed_face, 0, pixel_upscale, 1, "IMAGE")
        b.add_link(pixel_upscale, 0, set_final_image, 0, "IMAGE")

        # Review final + save
        b.add_link(get_final_image, 0, review_final, 0, "IMAGE")
        b.add_link(review_final, 0, set_reviewed_final, 0, "IMAGE")
        prev_labels = empty_labels
        for add_id, source, get_id in add_nodes:
            b.add_link(prev_labels, 0, add_id, 2, "SAVE_LABELS")
            if source == "text" and get_id is not None:
                b.add_link(get_id, 0, add_id, 3, "STRING")
            elif source == "integer" and get_id is not None:
                b.add_link(get_id, 0, add_id, 4, "INT")
            elif source == "flag" and get_id is not None:
                b.add_link(get_id, 0, add_id, 6, "BOOLEAN")
            prev_labels = add_id
        b.add_link(last_labels, 0, save_path, 0, "SAVE_LABELS")
        b.add_link(get_reviewed_final, 0, save_image, 0, "IMAGE")
        b.add_link(save_path, 0, save_image, 1, "STRING")
        b.add_link(last_labels, 0, save_image, 2, "SAVE_LABELS")

        groups = [
            {
                "id": 1,
                "title": "Prompts",
                "bounding": [-680, -360, 1020, 1200],
                "color": "#3f9e6d",
                "flags": {},
            },
            {
                "id": 2,
                "title": "Sampler",
                "bounding": [1360, -560, 1280, 520],
                "color": "#a13030",
                "flags": {},
            },
            {
                "id": 3,
                "title": "Face detailer",
                "bounding": [1360, 580, 1280, 1100],
                "color": "#8a6a2f",
                "flags": {},
            },
            {
                "id": 4,
                "title": "Pixel upscale",
                "bounding": [3380, 580, 1020, 280],
                "color": "#3f6f9e",
                "flags": {},
            },
            {
                "id": 5,
                "title": "Review",
                "bounding": [3240, -1260, 1280, 860],
                "color": "#3f789e",
                "flags": {},
            },
            {
                "id": 6,
                "title": "Save",
                "bounding": [3320, -260, 1440, 980],
                "color": "#6a4c93",
                "flags": {},
            },
        ]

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
                "ds": {"scale": 0.45, "offset": [200, 400]},
                "frontendVersion": "1.61.21",
            },
            "version": 0.4,
            "seed_widgets": {},
        }


def main() -> None:
    data = Builder().build()
    OUT.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"Wrote {OUT} ({len(data['nodes'])} nodes, {len(data['links'])} links)")


if __name__ == "__main__":
    main()
