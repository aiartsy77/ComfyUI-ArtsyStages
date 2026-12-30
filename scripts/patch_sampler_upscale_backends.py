"""Patch gen_illustrious_cards_polish_upscale_face_eye.json with alternate upscale backend groups."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[1] / "workflows" / "image" / "generate" / "gen_illustrious_cards_polish_upscale_face_eye.json"

NODE_UPSCALE_CONTROL = 282
NODE_USDU = 75
NODE_SET_UPSCALE_IMAGE = 168
NODE_GET_REVIEWED_POLISH = 231
NODE_UPSCALE_PROMPT = 69
NODE_GET_BASE_WIDTH = 312
NODE_GET_BASE_HEIGHT = 313
NODE_GET_UPSCALE_FACTOR = 324
NODE_MAIN_GROUP_CONTROLLER = 58

VER = "0.49.3"
UE = {"widget_ue_connectable": {}, "version": "8.0.1", "input_ue_unconnectable": {}}


def props(name: str, *, cnr: str = "comfy-core") -> dict:
    return {
        "cnr_id": cnr,
        "ver": VER,
        "Node name for S&R": name,
        "ue_properties": deepcopy(UE),
    }


CHECKPOINT_BRANCHES = [
    {
        "key": "krea_2",
        "group": "Upscale Krea 2",
        "title": "Krea 2 Upscale",
        "ckpt": "krea2/hyphoria_krea2_int8_convrot.safetensors",
        "steps": 20,
        "cfg": 4.0,
        "denoise": 0.42,
        "sampler": "euler",
        "scheduler": "normal",
        "negative": "blurry, low quality, watermark, text, deformed, bad anatomy",
    },
    {
        "key": "krea_2_turbo",
        "group": "Upscale Krea 2 Turbo",
        "title": "Krea 2 Turbo Upscale",
        "ckpt": "krea2/krea2_turbo_fp8_scaled.safetensors",
        "steps": 8,
        "cfg": 1.0,
        "denoise": 0.45,
        "sampler": "euler",
        "scheduler": "simple",
        "negative": "blurry, low quality, watermark, text, deformed",
    },
    {
        "key": "moss",
        "group": "Upscale MOSS",
        "title": "MOSS Upscale",
        "ckpt": "moss/moss_image_sft_int8_convrot.safetensors",
        "steps": 20,
        "cfg": 5.0,
        "denoise": 0.4,
        "sampler": "euler",
        "scheduler": "normal",
        "negative": "blurry, low quality, worst quality, watermark, text",
    },
    {
        "key": "flux_dev",
        "group": "Upscale Flux Dev",
        "title": "Flux Dev Upscale",
        "ckpt": "flux/flux_dev.safetensors",
        "steps": 20,
        "cfg": 3.5,
        "denoise": 0.35,
        "sampler": "euler",
        "scheduler": "simple",
        "negative": "low quality, blurry, watermark, text",
    },
    {
        "key": "flux_2_klein_9b",
        "group": "Upscale Flux 2 Klein",
        "title": "Flux 2 Klein Upscale",
        "ckpt": "flux/flux-2-klein-9b-fp8.safetensors",
        "steps": 12,
        "cfg": 1.0,
        "denoise": 0.4,
        "sampler": "euler",
        "scheduler": "simple",
        "negative": "low quality, blurry, watermark, text",
    },
    {
        "key": "flux_2_klein_base_9b",
        "group": "Upscale Flux 2 Klein Base 9B",
        "title": "Flux 2 Klein Base 9B Upscale",
        "ckpt": "flux/flux-2-klein-base-9b-fp8.safetensors",
        "steps": 20,
        "cfg": 4.0,
        "denoise": 0.4,
        "sampler": "euler",
        "scheduler": "simple",
        "negative": "low quality, blurry, watermark, text",
    },
    {
        "key": "flux_2_klein_4b",
        "group": "Upscale Flux 2 Klein 4B",
        "title": "Flux 2 Klein 4B Upscale",
        "ckpt": "flux/flux-2-klein-4b-fp8.safetensors",
        "steps": 4,
        "cfg": 1.0,
        "denoise": 0.4,
        "sampler": "euler",
        "scheduler": "simple",
        "negative": "low quality, blurry, watermark, text",
    },
    {
        "key": "flux_2_klein_base_4b",
        "group": "Upscale Flux 2 Klein Base 4B",
        "title": "Flux 2 Klein Base 4B Upscale",
        "ckpt": "flux/flux-2-klein-base-4b.safetensors",
        "steps": 20,
        "cfg": 4.0,
        "denoise": 0.4,
        "sampler": "euler",
        "scheduler": "simple",
        "negative": "low quality, blurry, watermark, text",
    },
]

PICK_KEYS = [
    "illustrious",
    "krea_2",
    "krea_2_turbo",
    "minimax_h3_image",
    "moss",
    "flux_dev",
    "flux_2_klein_9b",
    "flux_2_klein_base_9b",
    "flux_2_klein_4b",
    "flux_2_klein_base_4b",
]


class Builder:
    def __init__(self, data: dict) -> None:
        self.data = data
        self.nodes = data["nodes"]
        self.links = data["links"]
        self.node_by_id = {n["id"]: n for n in self.nodes}
        self.nid = max(n["id"] for n in self.nodes)
        self.lid = max(l[0] for l in self.links)

    def next_node(self) -> int:
        self.nid += 1
        return self.nid

    def next_link(self) -> int:
        self.lid += 1
        return self.lid

    def link(self, src: int, src_slot: int, dst: int, dst_slot: int, typ: str) -> int:
        lid = self.next_link()
        self.links.append([lid, src, src_slot, dst, dst_slot, typ])
        src_node = self.node_by_id[src]
        while len(src_node["outputs"]) <= src_slot:
            src_node["outputs"].append({"name": "*", "type": typ, "links": []})
        out = src_node["outputs"][src_slot]
        out.setdefault("links", [])
        if lid not in out["links"]:
            out["links"].append(lid)
        return lid

    def add_checkpoint_branch(self, spec: dict, *, x: int, y: int, resolve_id: int, pick_id: int, seed_id: int) -> None:
        scale_id = self.next_node()
        ckpt_id = self.next_node()
        pos_id = self.next_node()
        neg_id = self.next_node()
        encode_id = self.next_node()
        samp_id = self.next_node()
        decode_id = self.next_node()

        self.nodes.extend(
            [
                {
                    "id": scale_id,
                    "type": "ImageScale",
                    "pos": [x, y],
                    "size": [280, 130],
                    "flags": {},
                    "order": 0,
                    "mode": 0,
                    "properties": props("ImageScale"),
                    "inputs": [
                        {"name": "image", "type": "IMAGE", "link": None},
                        {"name": "width", "type": "INT", "widget": {"name": "width"}, "link": None},
                        {"name": "height", "type": "INT", "widget": {"name": "height"}, "link": None},
                    ],
                    "outputs": [{"name": "IMAGE", "type": "IMAGE", "slot_index": 0, "links": []}],
                    "title": f"Scale {spec['title']}",
                    "widgets_values": ["lanczos", 0, 0, "disabled"],
                },
                {
                    "id": ckpt_id,
                    "type": "CheckpointLoaderSimple",
                    "pos": [x, y + 160],
                    "size": [360, 100],
                    "flags": {},
                    "order": 0,
                    "mode": 0,
                    "properties": props("CheckpointLoaderSimple"),
                    "inputs": [],
                    "outputs": [
                        {"name": "MODEL", "type": "MODEL", "slot_index": 0, "links": []},
                        {"name": "CLIP", "type": "CLIP", "slot_index": 1, "links": []},
                        {"name": "VAE", "type": "VAE", "slot_index": 2, "links": []},
                    ],
                    "title": spec["title"],
                    "widgets_values": [spec["ckpt"]],
                },
                {
                    "id": pos_id,
                    "type": "CLIPTextEncode",
                    "pos": [x + 400, y],
                    "size": [340, 110],
                    "flags": {},
                    "order": 0,
                    "mode": 0,
                    "properties": props("CLIPTextEncode"),
                    "inputs": [
                        {"name": "clip", "type": "CLIP", "link": None},
                        {"name": "text", "type": "STRING", "widget": {"name": "text"}, "link": None},
                    ],
                    "outputs": [{"name": "CONDITIONING", "type": "CONDITIONING", "slot_index": 0, "links": []}],
                    "title": f"{spec['title']} Positive",
                    "widgets_values": [""],
                },
                {
                    "id": neg_id,
                    "type": "CLIPTextEncode",
                    "pos": [x + 400, y + 140],
                    "size": [340, 100],
                    "flags": {},
                    "order": 0,
                    "mode": 0,
                    "properties": props("CLIPTextEncode"),
                    "inputs": [{"name": "clip", "type": "CLIP", "link": None}],
                    "outputs": [{"name": "CONDITIONING", "type": "CONDITIONING", "slot_index": 0, "links": []}],
                    "title": f"{spec['title']} Negative",
                    "widgets_values": [spec["negative"]],
                },
                {
                    "id": encode_id,
                    "type": "VAEEncode",
                    "pos": [x + 780, y],
                    "size": [210, 60],
                    "flags": {},
                    "order": 0,
                    "mode": 0,
                    "properties": props("VAEEncode"),
                    "inputs": [
                        {"name": "pixels", "type": "IMAGE", "link": None},
                        {"name": "vae", "type": "VAE", "link": None},
                    ],
                    "outputs": [{"name": "LATENT", "type": "LATENT", "slot_index": 0, "links": []}],
                },
                {
                    "id": samp_id,
                    "type": "KSampler",
                    "pos": [x + 770, y + 90],
                    "size": [320, 474],
                    "flags": {},
                    "order": 0,
                    "mode": 0,
                    "properties": props("KSampler"),
                    "inputs": [
                        {"name": "model", "type": "MODEL", "link": None},
                        {"name": "positive", "type": "CONDITIONING", "link": None},
                        {"name": "negative", "type": "CONDITIONING", "link": None},
                        {"name": "latent_image", "type": "LATENT", "link": None},
                        {"name": "seed", "type": "INT", "widget": {"name": "seed"}, "link": None},
                    ],
                    "outputs": [{"name": "LATENT", "type": "LATENT", "slot_index": 0, "links": []}],
                    "widgets_values": [
                        0,
                        "fixed",
                        spec["steps"],
                        spec["cfg"],
                        spec["sampler"],
                        spec["scheduler"],
                        spec["denoise"],
                    ],
                },
                {
                    "id": decode_id,
                    "type": "VAEDecode",
                    "pos": [x + 1120, y + 40],
                    "size": [210, 60],
                    "flags": {},
                    "order": 0,
                    "mode": 0,
                    "properties": props("VAEDecode"),
                    "inputs": [
                        {"name": "samples", "type": "LATENT", "link": None},
                        {"name": "vae", "type": "VAE", "link": None},
                    ],
                    "outputs": [{"name": "IMAGE", "type": "IMAGE", "slot_index": 0, "links": []}],
                },
            ]
        )
        for node in self.nodes[-7:]:
            self.node_by_id[node["id"]] = node

        self.link(NODE_GET_REVIEWED_POLISH, 0, scale_id, 0, "IMAGE")
        self.link(resolve_id, 0, scale_id, 1, "INT")
        self.link(resolve_id, 1, scale_id, 2, "INT")
        self.link(ckpt_id, 1, pos_id, 0, "CLIP")
        self.link(ckpt_id, 1, neg_id, 0, "CLIP")
        self.link(NODE_UPSCALE_PROMPT, 0, pos_id, 1, "STRING")
        self.link(scale_id, 0, encode_id, 0, "IMAGE")
        self.link(ckpt_id, 2, encode_id, 1, "VAE")
        self.link(ckpt_id, 0, samp_id, 0, "MODEL")
        self.link(pos_id, 0, samp_id, 1, "CONDITIONING")
        self.link(neg_id, 0, samp_id, 2, "CONDITIONING")
        self.link(encode_id, 0, samp_id, 3, "LATENT")
        self.link(seed_id, 0, samp_id, 4, "INT")
        self.link(samp_id, 0, decode_id, 0, "LATENT")
        self.link(ckpt_id, 2, decode_id, 1, "VAE")
        pick_slot = 1 + PICK_KEYS.index(spec["key"])
        self.link(decode_id, 0, pick_id, pick_slot, "IMAGE")

    def add_h3_branch(self, *, x: int, y: int, resolve_id: int, pick_id: int, seed_id: int) -> None:
        scale_id = self.next_node()
        unet_id = self.next_node()
        sigma_id = self.next_node()
        clip_id = self.next_node()
        vae_id = self.next_node()
        cond_id = self.next_node()
        zero_id = self.next_node()
        samp_id = self.next_node()
        decode_id = self.next_node()

        self.nodes.extend(
            [
                {
                    "id": scale_id,
                    "type": "ImageScale",
                    "pos": [x, y],
                    "size": [280, 130],
                    "flags": {},
                    "order": 0,
                    "mode": 0,
                    "properties": props("ImageScale"),
                    "inputs": [
                        {"name": "image", "type": "IMAGE", "link": None},
                        {"name": "width", "type": "INT", "widget": {"name": "width"}, "link": None},
                        {"name": "height", "type": "INT", "widget": {"name": "height"}, "link": None},
                    ],
                    "outputs": [{"name": "IMAGE", "type": "IMAGE", "slot_index": 0, "links": []}],
                    "title": "Scale H3 Image",
                    "widgets_values": ["lanczos", 0, 0, "disabled"],
                },
                {
                    "id": unet_id,
                    "type": "UNETLoader",
                    "pos": [x, y + 140],
                    "size": [400, 90],
                    "flags": {},
                    "order": 0,
                    "mode": 0,
                    "properties": props("UNETLoader"),
                    "inputs": [],
                    "outputs": [{"name": "MODEL", "type": "MODEL", "links": []}],
                    "widgets_values": ["minimax/minimax_h3_image_pruned_int8_convrot.safetensors", "default"],
                },
                {
                    "id": sigma_id,
                    "type": "MiniMaxH3SigmaShift",
                    "pos": [x + 420, y + 140],
                    "size": [280, 90],
                    "flags": {},
                    "order": 0,
                    "mode": 0,
                    "properties": {"Node name for S&R": "MiniMaxH3SigmaShift", "ue_properties": deepcopy(UE)},
                    "inputs": [{"name": "model", "type": "MODEL", "link": None}],
                    "outputs": [{"name": "MODEL", "type": "MODEL", "links": []}],
                    "widgets_values": [12.0, 3.0],
                },
                {
                    "id": clip_id,
                    "type": "CLIPLoader",
                    "pos": [x, y + 260],
                    "size": [400, 110],
                    "flags": {},
                    "order": 0,
                    "mode": 0,
                    "properties": props("CLIPLoader"),
                    "inputs": [],
                    "outputs": [{"name": "CLIP", "type": "CLIP", "links": []}],
                    "widgets_values": ["qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors", "minimax", "default"],
                },
                {
                    "id": vae_id,
                    "type": "VAELoader",
                    "pos": [x + 420, y + 260],
                    "size": [320, 70],
                    "flags": {},
                    "order": 0,
                    "mode": 0,
                    "properties": props("VAELoader"),
                    "inputs": [],
                    "outputs": [{"name": "VAE", "type": "VAE", "links": []}],
                    "widgets_values": ["minimax_h3_image_vae_fp16.safetensors"],
                },
                {
                    "id": cond_id,
                    "type": "MiniMaxH3ImageConditioning",
                    "pos": [x + 760, y],
                    "size": [360, 200],
                    "flags": {},
                    "order": 0,
                    "mode": 0,
                    "properties": {"Node name for S&R": "MiniMaxH3ImageConditioning", "ue_properties": deepcopy(UE)},
                    "inputs": [
                        {"name": "clip", "type": "CLIP", "link": None},
                        {"name": "vae", "shape": 7, "type": "VAE", "link": None},
                        {"name": "images.image_0", "shape": 7, "type": "IMAGE", "link": None},
                        {"name": "prompt", "type": "STRING", "widget": {"name": "prompt"}, "link": None},
                        {"name": "width", "type": "INT", "widget": {"name": "width"}, "link": None},
                        {"name": "height", "type": "INT", "widget": {"name": "height"}, "link": None},
                    ],
                    "outputs": [
                        {"name": "positive", "type": "CONDITIONING", "links": []},
                        {"name": "LATENT", "type": "LATENT", "links": []},
                    ],
                    "widgets_values": ["", 0, 0],
                },
                {
                    "id": zero_id,
                    "type": "ConditioningZeroOut",
                    "pos": [x + 760, y + 220],
                    "size": [260, 40],
                    "flags": {},
                    "order": 0,
                    "mode": 0,
                    "properties": props("ConditioningZeroOut"),
                    "inputs": [{"name": "conditioning", "type": "CONDITIONING", "link": None}],
                    "outputs": [{"name": "CONDITIONING", "type": "CONDITIONING", "links": []}],
                },
                {
                    "id": samp_id,
                    "type": "KSampler",
                    "pos": [x + 1140, y],
                    "size": [320, 470],
                    "flags": {},
                    "order": 0,
                    "mode": 0,
                    "properties": props("KSampler"),
                    "inputs": [
                        {"name": "model", "type": "MODEL", "link": None},
                        {"name": "positive", "type": "CONDITIONING", "link": None},
                        {"name": "negative", "type": "CONDITIONING", "link": None},
                        {"name": "latent_image", "type": "LATENT", "link": None},
                        {"name": "seed", "type": "INT", "widget": {"name": "seed"}, "link": None},
                    ],
                    "outputs": [{"name": "LATENT", "type": "LATENT", "links": []}],
                    "widgets_values": [0, "fixed", 6, 1.0, "euler", "simple", 0.42],
                },
                {
                    "id": decode_id,
                    "type": "VAEDecode",
                    "pos": [x + 1480, y + 80],
                    "size": [210, 60],
                    "flags": {},
                    "order": 0,
                    "mode": 0,
                    "properties": props("VAEDecode"),
                    "inputs": [
                        {"name": "samples", "type": "LATENT", "link": None},
                        {"name": "vae", "type": "VAE", "link": None},
                    ],
                    "outputs": [{"name": "IMAGE", "type": "IMAGE", "slot_index": 0, "links": []}],
                },
            ]
        )
        for node in self.nodes[-9:]:
            self.node_by_id[node["id"]] = node

        self.link(NODE_GET_REVIEWED_POLISH, 0, scale_id, 0, "IMAGE")
        self.link(resolve_id, 0, scale_id, 1, "INT")
        self.link(resolve_id, 1, scale_id, 2, "INT")
        self.link(unet_id, 0, sigma_id, 0, "MODEL")
        self.link(clip_id, 0, cond_id, 0, "CLIP")
        self.link(vae_id, 0, cond_id, 1, "VAE")
        self.link(scale_id, 0, cond_id, 2, "IMAGE")
        self.link(NODE_UPSCALE_PROMPT, 0, cond_id, 3, "STRING")
        self.link(resolve_id, 0, cond_id, 4, "INT")
        self.link(resolve_id, 1, cond_id, 5, "INT")
        self.link(cond_id, 0, zero_id, 0, "CONDITIONING")
        self.link(sigma_id, 0, samp_id, 0, "MODEL")
        self.link(cond_id, 0, samp_id, 1, "CONDITIONING")
        self.link(zero_id, 0, samp_id, 2, "CONDITIONING")
        self.link(cond_id, 1, samp_id, 3, "LATENT")
        self.link(seed_id, 0, samp_id, 4, "INT")
        self.link(samp_id, 0, decode_id, 0, "LATENT")
        self.link(vae_id, 0, decode_id, 1, "VAE")
        pick_slot = 1 + PICK_KEYS.index("minimax_h3_image")
        self.link(decode_id, 0, pick_id, pick_slot, "IMAGE")

    def patch(self) -> None:
        resolve_id = self.next_node()
        pick_id = self.next_node()
        backend_gc_id = self.next_node()

        resolve_node = {
            "id": resolve_id,
            "type": "ArtsyStages_ResolveUpscaleTargetSize",
            "pos": [6940, 1880],
            "size": [300, 90],
            "flags": {},
            "order": 0,
            "mode": 0,
            "properties": {"Node name for S&R": "ArtsyStages_ResolveUpscaleTargetSize", "ue_properties": deepcopy(UE)},
            "inputs": [
                {"name": "base_width", "type": "INT", "link": None},
                {"name": "base_height", "type": "INT", "link": None},
                {"name": "upscale_by", "type": "FLOAT", "link": None},
            ],
            "outputs": [
                {"name": "width", "type": "INT", "slot_index": 0, "links": []},
                {"name": "height", "type": "INT", "slot_index": 1, "links": []},
            ],
            "title": "Upscale Target Size",
        }
        pick_node = {
            "id": pick_id,
            "type": "ArtsyStages_PickUpscaleImage",
            "pos": [6940, 2050],
            "size": [320, 260],
            "flags": {},
            "order": 0,
            "mode": 0,
            "properties": {"Node name for S&R": "ArtsyStages_PickUpscaleImage", "ue_properties": deepcopy(UE)},
            "inputs": [
                {"name": "backend", "type": "STRING", "link": None},
                {"name": "illustrious", "shape": 7, "type": "IMAGE", "link": None},
                {"name": "krea_2", "shape": 7, "type": "IMAGE"},
                {"name": "krea_2_turbo", "shape": 7, "type": "IMAGE"},
                {"name": "minimax_h3_image", "shape": 7, "type": "IMAGE"},
                {"name": "moss", "shape": 7, "type": "IMAGE"},
                {"name": "flux_dev", "shape": 7, "type": "IMAGE"},
                {"name": "flux_2_klein_9b", "shape": 7, "type": "IMAGE"},
                {"name": "flux_2_klein_base_9b", "shape": 7, "type": "IMAGE"},
                {"name": "flux_2_klein_4b", "shape": 7, "type": "IMAGE"},
                {"name": "flux_2_klein_base_4b", "shape": 7, "type": "IMAGE"},
            ],
            "outputs": [{"name": "image", "type": "IMAGE", "slot_index": 0, "links": []}],
            "title": "Pick Upscale Image",
        }
        self.nodes.extend([resolve_node, pick_node])
        self.node_by_id[resolve_id] = resolve_node
        self.node_by_id[pick_id] = pick_node

        control = self.node_by_id[NODE_UPSCALE_CONTROL]
        enabled_links = list(self.node_by_id[NODE_UPSCALE_CONTROL]["outputs"][0].get("links", []))
        strength_links = list(self.node_by_id[NODE_UPSCALE_CONTROL]["outputs"][1].get("links", []))
        control["type"] = "ArtsyStages_UpscaleBackendControl"
        control["size"] = [300, 160]
        control["title"] = "Upscale Control"
        control["properties"]["Node name for S&R"] = "ArtsyStages_UpscaleBackendControl"
        widgets = control.get("widgets_values", [True, "medium"])
        while len(widgets) < 3:
            widgets.append("Illustrious")
        widgets[2] = "Illustrious"
        control["widgets_values"] = widgets
        control["outputs"] = [
            {"name": "enabled", "type": "BOOLEAN", "slot_index": 0, "links": enabled_links},
            {"name": "strength", "type": "STRING", "slot_index": 1, "links": strength_links},
            {"name": "backend", "type": "STRING", "slot_index": 2, "links": []},
            {"name": "group_illustrious", "type": "BOOLEAN", "slot_index": 3, "links": []},
            {"name": "group_krea_2", "type": "BOOLEAN", "slot_index": 4, "links": []},
            {"name": "group_krea_2_turbo", "type": "BOOLEAN", "slot_index": 5, "links": []},
            {"name": "group_h3_image", "type": "BOOLEAN", "slot_index": 6, "links": []},
            {"name": "group_moss", "type": "BOOLEAN", "slot_index": 7, "links": []},
            {"name": "group_flux_dev", "type": "BOOLEAN", "slot_index": 8, "links": []},
            {"name": "group_flux_2_klein", "type": "BOOLEAN", "slot_index": 9, "links": []},
            {"name": "group_flux_2_klein_base_9b", "type": "BOOLEAN", "slot_index": 10, "links": []},
            {"name": "group_flux_2_klein_4b", "type": "BOOLEAN", "slot_index": 11, "links": []},
            {"name": "group_flux_2_klein_base_4b", "type": "BOOLEAN", "slot_index": 12, "links": []},
        ]

        backend_titles = [
            ("Upscale", 3),
            ("Upscale Krea 2", 4),
            ("Upscale Krea 2 Turbo", 5),
            ("Upscale MiniMax H3 Image", 6),
            ("Upscale MOSS", 7),
            ("Upscale Flux Dev", 8),
            ("Upscale Flux 2 Klein", 9),
            ("Upscale Flux 2 Klein Base 9B", 10),
            ("Upscale Flux 2 Klein 4B", 11),
            ("Upscale Flux 2 Klein Base 4B", 12),
        ]
        gc_inputs = [{"name": "↦ patch", "type": "SWITCHBOARD_PATCH", "link": None}]
        gc_controls = []
        for title, _ in backend_titles:
            gc_inputs.append({"name": title, "type": "BOOLEAN", "link": None})
            gc_controls.append({"key": title, "label": title, "enabled": True, "disableMode": "bypass", "invert": False})
        backend_gc = {
            "id": backend_gc_id,
            "type": "Group Controller",
            "pos": [1896, 3060],
            "size": [520, 460],
            "flags": {},
            "order": 0,
            "mode": 0,
            "properties": {
                "controls": gc_controls,
                "ue_properties": {"widget_ue_connectable": {title: True for title, _ in backend_titles}, **deepcopy(UE)},
            },
            "inputs": gc_inputs,
            "outputs": [],
            "title": "Upscale Backend Groups",
        }
        self.nodes.append(backend_gc)
        self.node_by_id[backend_gc_id] = backend_gc

        seed_id = None
        for link in self.links:
            if link[3] == NODE_USDU and link[4] == 6:
                seed_id = link[1]
                break
        if seed_id is None:
            seed_id = 185

        self.link(NODE_GET_BASE_WIDTH, 0, resolve_id, 0, "INT")
        self.link(NODE_GET_BASE_HEIGHT, 0, resolve_id, 1, "INT")
        self.link(NODE_GET_UPSCALE_FACTOR, 0, resolve_id, 2, "FLOAT")
        self.link(NODE_UPSCALE_CONTROL, 2, pick_id, 0, "STRING")

        self.links[:] = [l for l in self.links if l[0] != 186]
        self.link(NODE_USDU, 0, pick_id, 1, "IMAGE")
        self.link(pick_id, 0, NODE_SET_UPSCALE_IMAGE, 0, "IMAGE")

        x_base = 6980
        y_base = 1880
        y_step = 900
        for idx, spec in enumerate(CHECKPOINT_BRANCHES):
            self.add_checkpoint_branch(spec, x=x_base, y=y_base + idx * y_step, resolve_id=resolve_id, pick_id=pick_id, seed_id=seed_id)
        self.add_h3_branch(
            x=x_base,
            y=y_base + len(CHECKPOINT_BRANCHES) * y_step,
            resolve_id=resolve_id,
            pick_id=pick_id,
            seed_id=seed_id,
        )

        for input_idx, (title, out_slot) in enumerate(backend_titles, start=1):
            self.link(NODE_UPSCALE_CONTROL, out_slot, backend_gc_id, input_idx, "BOOLEAN")

        self.links[:] = [l for l in self.links if l[0] != 95]
        self.link(NODE_UPSCALE_CONTROL, 3, NODE_MAIN_GROUP_CONTROLLER, 3, "BOOLEAN")

        max_gid = max(g["id"] for g in self.data["groups"])
        for idx, spec in enumerate(CHECKPOINT_BRANCHES):
            self.data["groups"].append(
                {
                    "id": max_gid + 1 + idx,
                    "title": spec["group"],
                    "bounding": [x_base - 20, y_base + idx * y_step - 20, 1720, 760],
                    "color": "#3f6f9e",
                    "flags": {},
                }
            )
        h3_idx = len(CHECKPOINT_BRANCHES)
        self.data["groups"].append(
            {
                "id": max_gid + 1 + h3_idx,
                "title": "Upscale MiniMax H3 Image",
                "bounding": [x_base - 20, y_base + h3_idx * y_step - 20, 1720, 760],
                "color": "#3f6f9e",
                "flags": {},
            }
        )

        self.data["last_node_id"] = self.nid
        self.data["last_link_id"] = self.lid


def main() -> None:
    data = json.loads(WORKFLOW.read_text(encoding="utf-8"))
    Builder(data).patch()
    WORKFLOW.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"Updated {WORKFLOW}")


if __name__ == "__main__":
    main()