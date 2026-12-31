"""Build workflows/image/generate/gen_minimax_h3_image_cards.json — MiniMax H3 Image card generate workflow."""

from __future__ import annotations

import json
import uuid
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "workflows" / "image" / "generate" / "gen_minimax_h3_image_cards.json"

VER = "0.49.3"
UE = {"widget_ue_connectable": {}, "version": "8.0.1", "input_ue_unconnectable": {}}
ARTSY = "aiartsy77/ComfyUI-ArtsyStages"
FAMILY = "minimax_h3_image"
CHECKPOINT_CARD = "minimax_h3_image_int8.yaml"
CHARACTER_CARD = "elaine.yaml"
BASE_CARD = "FEMALE_IMAGE.yaml"
STYLE_PROMPT_CARD = "photographic.yaml"
POSE = "HAND_ON_HIP"
PERSPECTIVE = "FRONT_FULL"
EXPRESSION = "CALM"

INSTRUCTIONS = (
    "MiniMax H3 Image cards workflow.\n"
    "Pick a character card, compose pose/perspective/expression, choose a style prompt and optional style LoRAs.\n"
    "Checkpoint card loads the H3 DiT, CLIP, and VAE. Sampler: euler / simple, 6 steps, CFG 1.\n"
    "Review is leftmost. Groups talk through KJ Set/Get.\n"
    "Save profile minimax_h3_image, mode character: {gallery}/{character}/{tag}_{seed}.png"
)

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

    def add_review(self, title: str, pos: tuple[float, float]) -> int:
        return self.add_node(
            "ArtsyStages_ReviewImage",
            pos,
            (380, 680),
            title=title,
            widgets=["pass", "(from input)", False, "image", ""],
            widgets_named={
                "mode": "pass",
                "loaded_image": "(from input)",
                "skip_pause": False,
                "upload": "image",
                "review_preview": "",
            },
            properties=artsy_props("ArtsyStages_ReviewImage"),
            inputs=[{"name": "image", "shape": 7, "type": "IMAGE", "link": None}],
            outputs=[{"name": "image", "type": "IMAGE", "links": []}],
            color=("#322", "#533"),
        )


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
        inputs=[item.copy() for item in SAVE_ADD_INPUTS],
        outputs=[{"name": "labels", "type": "SAVE_LABELS", "links": []}],
        color=("#223", "#335"),
    )


def load_card_node(
    b: Builder,
    type_: str,
    title: str,
    card: str,
    pos: tuple[float, float],
    output_type: str,
    *,
    emit_id: bool = False,
) -> int:
    outputs = [{"name": "card", "type": output_type, "links": []}]
    if emit_id:
        outputs.append({"name": "id", "type": "STRING", "links": []})
    return b.add_node(
        type_,
        pos,
        (340, 80),
        title=title,
        widgets=[card],
        widgets_named={"card": card},
        properties=artsy_props(type_),
        inputs=[{"name": "card", "type": "STRING", "widget": {"name": "card"}, "link": None}],
        outputs=outputs,
    )


def build() -> dict:
    b = Builder()
    navy = ("#2a363b", "#3f5159")
    sampler_c = ("#322", "#533")

    b.add_note("Instructions", INSTRUCTIONS, (40, -280), (420, 220))

    # --- Review (leftmost) ---
    get_sampler_image = b.add_get("sampler_image", "IMAGE", (60, 40))
    review = b.add_review("Review Sampler", (60, 120))
    set_reviewed = b.add_set("reviewed_sampler_image", "IMAGE", (60, 820))

    # --- Character scene composition ---
    character = b.add_node(
        "ArtsyStages_SelectMinimaxH3ImageCharacter",
        (560, 40),
        (360, 180),
        title="Select Character",
        widgets=[CHARACTER_CARD, False, 1.0],
        widgets_named={"card": CHARACTER_CARD, "override_weight": False, "weight": 1.0},
        properties=artsy_props("ArtsyStages_SelectMinimaxH3ImageCharacter"),
        inputs=[
            {"name": "card", "type": "STRING", "widget": {"name": "card"}, "link": None},
            {"name": "override_weight", "type": "BOOLEAN", "widget": {"name": "override_weight"}, "link": None},
            {"name": "weight", "type": "FLOAT", "widget": {"name": "weight"}, "link": None},
        ],
        outputs=[
            {"name": "character_card", "type": "CHARACTER_CARD", "links": []},
            {"name": "character", "type": "STRING", "links": []},
            {"name": "character_lora", "type": "STRING", "links": []},
        ],
        color=navy,
    )
    compose = b.add_node(
        "ArtsyStages_ComposeNaturalScene",
        (560, 250),
        (360, 280),
        title="Compose Scene",
        widgets=[POSE, PERSPECTIVE, EXPRESSION, ""],
        widgets_named={"pose": POSE, "perspective": PERSPECTIVE, "expression": EXPRESSION, "extra": ""},
        properties=artsy_props("ArtsyStages_ComposeNaturalScene"),
        inputs=[
            {"name": "pose", "type": "STRING", "widget": {"name": "pose"}, "link": None},
            {"name": "perspective", "type": "STRING", "widget": {"name": "perspective"}, "link": None},
            {"name": "expression", "type": "STRING", "widget": {"name": "expression"}, "link": None},
            {"name": "extra", "type": "STRING", "widget": {"name": "extra"}, "link": None},
        ],
        outputs=[
            {"name": "selection", "type": "SCENE_SELECTION", "links": []},
            {"name": "combo", "type": "STRING", "links": []},
        ],
        color=navy,
    )
    resolve_scene = b.add_node(
        "ArtsyStages_ResolveNaturalScene",
        (960, 250),
        (340, 160),
        title="Resolve Scene",
        widgets=[0],
        widgets_named={"seed": 0},
        properties=artsy_props("ArtsyStages_ResolveNaturalScene"),
        inputs=[
            {"name": "seed", "type": "INT", "widget": {"name": "seed"}, "link": None},
            {"name": "selection", "shape": 7, "type": "SCENE_SELECTION", "link": None},
            {"name": "combo", "shape": 7, "type": "STRING", "widget": {"name": "combo"}, "link": None},
        ],
        outputs=[
            {"name": "description", "type": "STRING", "links": []},
            {"name": "pose", "type": "STRING", "links": []},
            {"name": "perspective", "type": "STRING", "links": []},
            {"name": "expression", "type": "STRING", "links": []},
            {"name": "combo", "type": "STRING", "links": []},
        ],
        color=navy,
    )
    base_card = load_card_node(
        b,
        "ArtsyStages_LoadMinimaxH3ImageBasePromptCard",
        "Base Prompt",
        BASE_CARD,
        (560, 560),
        "BASE_PROMPT_CARD",
    )
    extra = b.add_text("Extra detail", "", (560, 680), (360, 140))
    seed = b.add_node(
        "ArtsyStages_Seed",
        (560, 850),
        (240, 82),
        title="Seed",
        widgets=[1, "randomize"],
        widgets_named={"seed": 1, "control_after_generate": "randomize"},
        properties=artsy_props("ArtsyStages_Seed"),
        outputs=[{"name": "seed", "type": "INT", "links": []}],
        color=navy,
    )
    resolution = b.add_node(
        "ArtsyStages_BaseResolution",
        (820, 850),
        (320, 298),
        title="Output size",
        widgets=["", "megapixels", 2048, 2048, 1, 4, "3:4", 1, "32"],
        widgets_named={
            "mode": "megapixels",
            "width": 2048,
            "height": 2048,
            "upscale_by": 1,
            "megapixels": 4,
            "ratio": "3:4",
            "upscale_megapixels": 1,
            "multiple": "32",
        },
        properties=artsy_props("ArtsyStages_BaseResolution"),
        outputs=[
            {"name": "width", "type": "INT", "links": []},
            {"name": "height", "type": "INT", "links": []},
            {"name": "upscale_by", "type": "FLOAT", "links": None},
        ],
        color=navy,
    )
    assemble = b.add_node(
        "ArtsyStages_AssembleNaturalLanguageCharacterPrompt",
        (960, 560),
        (420, 360),
        title="Assemble Character Prompt",
        widgets=["", "", "", "", "", "", ""],
        widgets_named={
            "pose": "",
            "perspective": "",
            "expression": "",
            "character_yaml": "",
            "location": "",
            "style_prompt_override": "",
            "extra": "",
        },
        properties=artsy_props("ArtsyStages_AssembleNaturalLanguageCharacterPrompt"),
        inputs=[
            {"name": "base_prompt_card", "type": "BASE_PROMPT_CARD", "link": None},
            {"name": "pose", "type": "STRING", "widget": {"name": "pose"}, "link": None},
            {"name": "perspective", "type": "STRING", "widget": {"name": "perspective"}, "link": None},
            {"name": "expression", "type": "STRING", "widget": {"name": "expression"}, "link": None},
            {"name": "character_card", "shape": 7, "type": "CHARACTER_CARD", "link": None},
            {"name": "character_yaml", "shape": 7, "type": "STRING", "widget": {"name": "character_yaml"}, "link": None},
            {"name": "clothing", "shape": 7, "type": "CLOTHING_CARD", "link": None},
            {"name": "location_card", "shape": 7, "type": "LOCATION_CARD", "link": None},
            {"name": "location", "shape": 7, "type": "STRING", "widget": {"name": "location"}, "link": None},
            {"name": "style_loras", "shape": 7, "type": "LORA_STACK", "link": None},
            {"name": "style_prompt_card", "shape": 7, "type": "STYLE_PROMPT_CARD", "link": None},
            {
                "name": "style_prompt_override",
                "shape": 7,
                "type": "STRING",
                "widget": {"name": "style_prompt_override"},
                "link": None,
            },
            {"name": "extra", "shape": 7, "type": "STRING", "widget": {"name": "extra"}, "link": None},
        ],
        outputs=[
            {"name": "prompt", "type": "STRING", "links": []},
            {"name": "face_prompt", "type": "STRING", "links": []},
            {"name": "parts", "type": "PROMPT_PARTS", "links": []},
            {"name": "image_missing", "type": "STRING", "links": []},
            {"name": "preview", "type": "STRING", "links": []},
            {"name": "loras", "type": "LORA_STACK", "links": []},
        ],
        color=navy,
    )
    append_triggers = b.add_node(
        "ArtsyStages_AppendLoraTriggers",
        (1380, 560),
        (320, 80),
        title="Append LoRA Triggers",
        properties=artsy_props("ArtsyStages_AppendLoraTriggers"),
        inputs=[
            {"name": "prompt", "type": "STRING", "widget": {"name": "prompt"}, "link": None},
            {"name": "loras", "type": "LORA_STACK", "link": None},
        ],
        outputs=[
            {"name": "prompt", "type": "STRING", "links": []},
            {"name": "triggers", "type": "STRING", "links": []},
        ],
        color=navy,
    )

    set_sampler_prompt = b.add_set("sampler_prompt", "STRING", (1380, 680))
    set_loras = b.add_set("loras", "LORA_STACK", (1380, 750))
    set_character = b.add_set("character", "STRING", (1380, 820))
    set_character_lora = b.add_set("character_lora", "STRING", (1380, 890))
    set_seed = b.add_set("seed", "INT", (1380, 960))
    set_width = b.add_set("width", "INT", (1380, 1030))
    set_height = b.add_set("height", "INT", (1380, 1100))

    # --- Select checkpoint and styles ---
    select_ckpt = b.add_node(
        "ArtsyStages_SelectMinimaxH3ImageCheckpointCard",
        (1760, 40),
        (360, 140),
        title="Select MiniMax H3 Image Checkpoint Card",
        widgets=[CHECKPOINT_CARD],
        widgets_named={"card": CHECKPOINT_CARD},
        properties=artsy_props("ArtsyStages_SelectMinimaxH3ImageCheckpointCard"),
        inputs=[
            {"name": "card", "type": "STRING", "widget": {"name": "card"}, "link": None},
        ],
        outputs=[
            {"name": "card", "type": "CHECKPOINT_CARD", "links": []},
            {"name": "summary", "type": "STRING", "links": []},
        ],
    )
    override_ckpt = b.add_node(
        "ArtsyStages_OverrideCheckpointSettings",
        (1760, 210),
        (360, 360),
        title="Override Checkpoint Settings",
        widgets=[False, "euler", False, "simple", False, 1.0, False, 6],
        widgets_named={
            "override_sampler": False,
            "sampler": "euler",
            "override_scheduler": False,
            "scheduler": "simple",
            "override_cfg": False,
            "cfg": 1.0,
            "override_steps": False,
            "steps": 6,
        },
        properties=artsy_props("ArtsyStages_OverrideCheckpointSettings"),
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
    style_loras = b.add_node(
        "ArtsyStages_SelectMinimaxH3ImageStyleLoras",
        (2160, 40),
        (360, 160),
        title="Select Style LoRAs",
        widgets=["[]", "append style prompt"],
        widgets_named={"selection": "[]", "style_trigger_placement": "append style prompt"},
        properties=artsy_props("ArtsyStages_SelectMinimaxH3ImageStyleLoras"),
        inputs=[{"name": "selection", "type": "STRING", "widget": {"name": "selection"}, "link": None}],
        outputs=[
            {"name": "selection", "type": "STYLE_SELECTION", "links": []},
            {"name": "loras", "type": "LORA_STACK", "links": []},
            {"name": "summary", "type": "STRING", "links": []},
            {"name": "style_lora", "type": "STRING", "links": []},
        ],
    )
    style_prompt = load_card_node(
        b,
        "ArtsyStages_LoadMinimaxH3ImageStylePromptCard",
        "Style Prompt",
        STYLE_PROMPT_CARD,
        (2160, 230),
        "STYLE_PROMPT_CARD",
        emit_id=True,
    )
    set_checkpoint_card = b.add_set("checkpoint_card", "CHECKPOINT_CARD", (2160, 350))
    set_steps = b.add_set("steps", "INT", (2160, 420))
    set_cfg = b.add_set("cfg", "FLOAT", (2160, 490))
    set_sampler_name = b.add_set("sampler_name", "STRING", (2160, 560))
    set_scheduler = b.add_set("scheduler", "STRING", (2160, 630))
    set_checkpoint = b.add_set("checkpoint", "STRING", (2160, 700))
    set_style_lora = b.add_set("style_lora", "STRING", (2160, 770))
    set_style_prompt = b.add_set("style_prompt", "STRING", (2160, 840))
    set_style_loras = b.add_set("style_loras", "LORA_STACK", (2160, 910))
    set_style_prompt_card = b.add_set("style_prompt_card", "STYLE_PROMPT_CARD", (2160, 980))

    get_style_loras = b.add_get("style_loras", "LORA_STACK", (960, 940))
    get_style_prompt_card = b.add_get("style_prompt_card", "STYLE_PROMPT_CARD", (960, 1010))
    get_seed_resolve = b.add_get("seed", "INT", (960, 180))

    # --- Sample ---
    get_checkpoint_card = b.add_get("checkpoint_card", "CHECKPOINT_CARD", (2660, 40))
    load_ckpt = b.add_node(
        "ArtsyStages_LoadCheckpointCard",
        (2660, 120),
        (360, 120),
        title="Load Checkpoint Card",
        properties=artsy_props("ArtsyStages_LoadCheckpointCard"),
        inputs=[{"name": "card", "type": "CHECKPOINT_CARD", "link": None}],
        outputs=[
            {"name": "model", "type": "MODEL", "links": []},
            {"name": "clip", "type": "CLIP", "links": []},
            {"name": "vae", "type": "VAE", "links": []},
            {"name": "checkpoint", "type": "STRING", "links": []},
        ],
        color=sampler_c,
    )
    get_loras = b.add_get("loras", "LORA_STACK", (2660, 270))
    apply_loras = b.add_node(
        "ArtsyStages_ApplyLoraStack",
        (2660, 350),
        (320, 150),
        title="Apply LoRA Stack",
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
        color=sampler_c,
    )
    sigma = b.add_node(
        "MiniMaxH3SigmaShift",
        (2660, 530),
        (280, 90),
        widgets=[12, 3],
        widgets_named={"shift_video": 12, "shift_audio": 3},
        properties=props("MiniMaxH3SigmaShift"),
        inputs=[{"name": "model", "type": "MODEL", "link": None}],
        outputs=[{"name": "MODEL", "type": "MODEL", "links": []}],
        color=sampler_c,
    )
    get_prompt = b.add_get("sampler_prompt", "STRING", (3040, 40))
    get_width = b.add_get("width", "INT", (3040, 110))
    get_height = b.add_get("height", "INT", (3040, 180))
    cond = b.add_node(
        "MiniMaxH3ImageConditioning",
        (3040, 260),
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
        color=sampler_c,
    )
    zero = b.add_node(
        "ConditioningZeroOut",
        (3040, 570),
        (280, 50),
        inputs=[{"name": "conditioning", "type": "CONDITIONING", "link": None}],
        outputs=[{"name": "CONDITIONING", "type": "CONDITIONING", "links": []}],
        color=sampler_c,
    )
    get_seed = b.add_get("seed", "INT", (3500, 40))
    get_steps = b.add_get("steps", "INT", (3500, 110))
    get_cfg = b.add_get("cfg", "FLOAT", (3500, 180))
    get_sampler_name = b.add_get("sampler_name", "STRING", (3500, 250))
    get_scheduler = b.add_get("scheduler", "STRING", (3500, 320))
    sampler_name_bridge = b.add_node(
        "ArtsyStages_StringToSamplerName",
        (3740, 250),
        (240, 58),
        title="Sampler Name",
        inputs=[{"name": "sampler_name", "type": "STRING", "link": None}],
        outputs=[{"name": "sampler_name", "type": "COMBO", "links": []}],
        properties=artsy_props("ArtsyStages_StringToSamplerName"),
        color=sampler_c,
        collapsed=True,
    )
    scheduler_bridge = b.add_node(
        "ArtsyStages_StringToScheduler",
        (3740, 320),
        (240, 58),
        title="Scheduler",
        inputs=[{"name": "scheduler", "type": "STRING", "link": None}],
        outputs=[{"name": "scheduler", "type": "COMBO", "links": []}],
        properties=artsy_props("ArtsyStages_StringToScheduler"),
        color=sampler_c,
        collapsed=True,
    )
    sampler = b.add_node(
        "KSampler",
        (3500, 400),
        (330, 480),
        title="H3 Sampler",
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
            {"name": "steps", "type": "INT", "widget": {"name": "steps"}, "link": None},
            {"name": "cfg", "type": "FLOAT", "widget": {"name": "cfg"}, "link": None},
            {"name": "sampler_name", "type": "COMBO", "widget": {"name": "sampler_name"}, "link": None},
            {"name": "scheduler", "type": "COMBO", "widget": {"name": "scheduler"}, "link": None},
        ],
        outputs=[{"name": "LATENT", "type": "LATENT", "links": []}],
        color=sampler_c,
    )
    get_vae = b.add_get("vae", "VAE", (3500, 910))
    decode = b.add_node(
        "VAEDecode",
        (3880, 400),
        (210, 60),
        inputs=[
            {"name": "samples", "type": "LATENT", "link": None},
            {"name": "vae", "type": "VAE", "link": None},
        ],
        outputs=[{"name": "IMAGE", "type": "IMAGE", "links": []}],
        color=sampler_c,
    )
    set_vae = b.add_set("vae", "VAE", (3040, 640))
    set_sampler_image = b.add_set("sampler_image", "IMAGE", (3880, 490))

    # --- Save ---
    get_reviewed = b.add_get("reviewed_sampler_image", "IMAGE", (2660, 1040))
    get_seed_save = b.add_get("seed", "INT", (2660, 1110))
    get_width_save = b.add_get("width", "INT", (2660, 1180))
    get_height_save = b.add_get("height", "INT", (2660, 1250))
    get_prompt_save = b.add_get("sampler_prompt", "STRING", (2660, 1320))
    get_checkpoint_save = b.add_get("checkpoint", "STRING", (2660, 1390))
    get_character_save = b.add_get("character", "STRING", (2660, 1460))
    get_character_lora_save = b.add_get("character_lora", "STRING", (2660, 1530))
    get_style_lora_save = b.add_get("style_lora", "STRING", (2660, 1600))
    get_style_prompt_save = b.add_get("style_prompt", "STRING", (2660, 1670))
    empty_labels = b.add_node(
        "ArtsyStages_EmptySaveLabels",
        (3040, 1040),
        (240, 60),
        title="Empty save labels",
        properties=artsy_props("ArtsyStages_EmptySaveLabels"),
        outputs=[{"name": "labels", "type": "SAVE_LABELS", "links": []}],
        color=("#223", "#335"),
    )
    save_model = _add_save_prop(b, "model", (3040, 1130), widget_value="minimax_h3_image")
    save_workflow = _add_save_prop(b, "workflow_id", (3040, 1250), widget_value="gen_minimax_h3_image_cards")
    save_checkpoint = _add_save_prop(b, "checkpoint", (3040, 1370))
    save_seed = _add_save_prop(b, "seed", (3040, 1490))
    save_character = _add_save_prop(b, "character", (3380, 1130))
    save_character_lora = _add_save_prop(b, "character_lora", (3380, 1250))
    save_style_lora = _add_save_prop(b, "style_lora", (3380, 1370))
    save_style_prompt = _add_save_prop(b, "style_prompt", (3380, 1490))
    save_prompt = _add_save_prop(b, "sampler_prompt", (3720, 1130))
    save_width = _add_save_prop(b, "width", (3720, 1250))
    save_height = _add_save_prop(b, "height", (3720, 1370))
    resolve_path = b.add_node(
        "ArtsyStages_ResolveGenericSavePath",
        (3720, 1490),
        (340, 210),
        title="Resolve save path",
        widgets=["minimax_h3_image", "character", "", "", ""],
        widgets_named={
            "profile": "minimax_h3_image",
            "mode": "character",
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
        (4100, 1490),
        (360, 200),
        title="Save Image",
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

    # Links
    b.add_link(get_sampler_image, 0, review, 0, "IMAGE")
    b.add_link(review, 0, set_reviewed, 0, "IMAGE")

    b.add_link(seed, 0, set_seed, 0, "INT")

    return _finish(b, locals())


def _finish(b: Builder, ns: dict) -> dict:
    b.add_link(ns["get_seed_resolve"], 0, ns["resolve_scene"], 0, "INT")
    b.add_link(ns["compose"], 0, ns["resolve_scene"], 1, "SCENE_SELECTION")
    b.add_link(ns["resolve_scene"], 1, ns["assemble"], 1, "STRING")
    b.add_link(ns["resolve_scene"], 2, ns["assemble"], 2, "STRING")
    b.add_link(ns["resolve_scene"], 3, ns["assemble"], 3, "STRING")
    b.add_link(ns["base_card"], 0, ns["assemble"], 0, "BASE_PROMPT_CARD")
    b.add_link(ns["character"], 0, ns["assemble"], 4, "CHARACTER_CARD")
    b.add_link(ns["get_style_loras"], 0, ns["assemble"], 9, "LORA_STACK")
    b.add_link(ns["get_style_prompt_card"], 0, ns["assemble"], 10, "STYLE_PROMPT_CARD")
    b.add_link(ns["extra"], 0, ns["assemble"], 12, "STRING")
    b.add_link(ns["assemble"], 0, ns["append_triggers"], 0, "STRING")
    b.add_link(ns["assemble"], 5, ns["append_triggers"], 1, "LORA_STACK")
    b.add_link(ns["append_triggers"], 0, ns["set_sampler_prompt"], 0, "STRING")
    b.add_link(ns["assemble"], 5, ns["set_loras"], 0, "LORA_STACK")
    b.add_link(ns["character"], 1, ns["set_character"], 0, "STRING")
    b.add_link(ns["character"], 2, ns["set_character_lora"], 0, "STRING")
    b.add_link(ns["resolution"], 0, ns["set_width"], 0, "INT")
    b.add_link(ns["resolution"], 1, ns["set_height"], 0, "INT")

    b.add_link(ns["select_ckpt"], 0, ns["override_ckpt"], 0, "CHECKPOINT_CARD")
    b.add_link(ns["override_ckpt"], 0, ns["set_checkpoint_card"], 0, "CHECKPOINT_CARD")
    b.add_link(ns["override_ckpt"], 1, ns["set_steps"], 0, "INT")
    b.add_link(ns["override_ckpt"], 2, ns["set_cfg"], 0, "FLOAT")
    b.add_link(ns["override_ckpt"], 3, ns["set_sampler_name"], 0, "STRING")
    b.add_link(ns["override_ckpt"], 4, ns["set_scheduler"], 0, "STRING")
    b.add_link(ns["override_ckpt"], 5, ns["set_checkpoint"], 0, "STRING")
    b.add_link(ns["style_loras"], 1, ns["set_style_loras"], 0, "LORA_STACK")
    b.add_link(ns["style_loras"], 3, ns["set_style_lora"], 0, "STRING")
    b.add_link(ns["style_prompt"], 0, ns["set_style_prompt_card"], 0, "STYLE_PROMPT_CARD")
    b.add_link(ns["style_prompt"], 1, ns["set_style_prompt"], 0, "STRING")

    b.add_link(ns["get_checkpoint_card"], 0, ns["load_ckpt"], 0, "CHECKPOINT_CARD")
    b.add_link(ns["load_ckpt"], 0, ns["apply_loras"], 0, "MODEL")
    b.add_link(ns["load_ckpt"], 1, ns["apply_loras"], 1, "CLIP")
    b.add_link(ns["get_loras"], 0, ns["apply_loras"], 2, "LORA_STACK")
    b.add_link(ns["apply_loras"], 0, ns["sigma"], 0, "MODEL")
    b.add_link(ns["apply_loras"], 1, ns["cond"], 0, "CLIP")
    b.add_link(ns["get_prompt"], 0, ns["cond"], 1, "STRING")
    b.add_link(ns["get_width"], 0, ns["cond"], 2, "INT")
    b.add_link(ns["get_height"], 0, ns["cond"], 3, "INT")
    b.add_link(ns["load_ckpt"], 2, ns["cond"], 4, "VAE")
    b.add_link(ns["load_ckpt"], 2, ns["set_vae"], 0, "VAE")
    b.add_link(ns["cond"], 0, ns["zero"], 0, "CONDITIONING")
    b.add_link(ns["sigma"], 0, ns["sampler"], 0, "MODEL")
    b.add_link(ns["get_seed"], 0, ns["sampler"], 1, "INT")
    b.add_link(ns["cond"], 0, ns["sampler"], 2, "CONDITIONING")
    b.add_link(ns["zero"], 0, ns["sampler"], 3, "CONDITIONING")
    b.add_link(ns["cond"], 1, ns["sampler"], 4, "LATENT")
    b.add_link(ns["get_steps"], 0, ns["sampler"], 5, "INT")
    b.add_link(ns["get_cfg"], 0, ns["sampler"], 6, "FLOAT")
    b.add_link(ns["get_sampler_name"], 0, ns["sampler_name_bridge"], 0, "STRING")
    b.add_link(ns["sampler_name_bridge"], 0, ns["sampler"], 7, "COMBO")
    b.add_link(ns["get_scheduler"], 0, ns["scheduler_bridge"], 0, "STRING")
    b.add_link(ns["scheduler_bridge"], 0, ns["sampler"], 8, "COMBO")
    b.add_link(ns["sampler"], 0, ns["decode"], 0, "LATENT")
    b.add_link(ns["get_vae"], 0, ns["decode"], 1, "VAE")
    b.add_link(ns["decode"], 0, ns["set_sampler_image"], 0, "IMAGE")

    b.add_link(ns["empty_labels"], 0, ns["save_model"], 2, "SAVE_LABELS")
    b.add_link(ns["save_model"], 0, ns["save_workflow"], 2, "SAVE_LABELS")
    b.add_link(ns["save_workflow"], 0, ns["save_checkpoint"], 2, "SAVE_LABELS")
    b.add_link(ns["get_checkpoint_save"], 0, ns["save_checkpoint"], 3, "STRING")
    b.add_link(ns["save_checkpoint"], 0, ns["save_seed"], 2, "SAVE_LABELS")
    b.add_link(ns["get_seed_save"], 0, ns["save_seed"], 4, "INT")
    b.add_link(ns["save_seed"], 0, ns["save_character"], 2, "SAVE_LABELS")
    b.add_link(ns["get_character_save"], 0, ns["save_character"], 3, "STRING")
    b.add_link(ns["save_character"], 0, ns["save_character_lora"], 2, "SAVE_LABELS")
    b.add_link(ns["get_character_lora_save"], 0, ns["save_character_lora"], 3, "STRING")
    b.add_link(ns["save_character_lora"], 0, ns["save_style_lora"], 2, "SAVE_LABELS")
    b.add_link(ns["get_style_lora_save"], 0, ns["save_style_lora"], 3, "STRING")
    b.add_link(ns["save_style_lora"], 0, ns["save_style_prompt"], 2, "SAVE_LABELS")
    b.add_link(ns["get_style_prompt_save"], 0, ns["save_style_prompt"], 3, "STRING")
    b.add_link(ns["save_style_prompt"], 0, ns["save_prompt"], 2, "SAVE_LABELS")
    b.add_link(ns["get_prompt_save"], 0, ns["save_prompt"], 3, "STRING")
    b.add_link(ns["save_prompt"], 0, ns["save_width"], 2, "SAVE_LABELS")
    b.add_link(ns["get_width_save"], 0, ns["save_width"], 4, "INT")
    b.add_link(ns["save_width"], 0, ns["save_height"], 2, "SAVE_LABELS")
    b.add_link(ns["get_height_save"], 0, ns["save_height"], 4, "INT")
    b.add_link(ns["save_height"], 0, ns["resolve_path"], 0, "SAVE_LABELS")
    b.add_link(ns["get_reviewed"], 0, ns["save"], 0, "IMAGE")
    b.add_link(ns["resolve_path"], 0, ns["save"], 1, "STRING")
    b.add_link(ns["save_height"], 0, ns["save"], 2, "SAVE_LABELS")

    groups = [
        {
            "id": 1,
            "title": "Review",
            "bounding": [30, 10, 460, 900],
            "color": "#3f789e",
            "font_size": 24,
            "flags": {},
        },
        {
            "id": 2,
            "title": "Character scene composition",
            "bounding": [530, 10, 1180, 1180],
            "color": "#3f789e",
            "font_size": 24,
            "flags": {},
        },
        {
            "id": 3,
            "title": "Select checkpoint and styles",
            "bounding": [1730, 10, 840, 1060],
            "color": "#8A8",
            "font_size": 24,
            "flags": {},
        },
        {
            "id": 4,
            "title": "Sample",
            "bounding": [2630, 10, 1500, 980],
            "color": "#a1309b",
            "font_size": 24,
            "flags": {},
        },
        {
            "id": 5,
            "title": "Resolve file name and metadata and save",
            "bounding": [2630, 1010, 1860, 760],
            "color": "#b58b2a",
            "font_size": 24,
            "flags": {},
        },
    ]
    return {
        "id": str(uuid.uuid4()),
        "revision": 0,
        "last_node_id": b.nid,
        "last_link_id": b.lid,
        "nodes": b.nodes,
        "links": b.links,
        "groups": groups,
        "config": {},
        "extra": {
            "ds": {"scale": 0.55, "offset": [40, 80]},
            "frontendVersion": "1.61.21",
        },
        "version": 0.4,
    }


def main() -> None:
    data = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"Wrote {OUT} ({len(data['nodes'])} nodes, {len(data['links'])} links)")


if __name__ == "__main__":
    main()
