# gen_minimax_h3_image_manual.json

**MiniMax H3 Image** manual-prompt workflow: text-to-image at a chosen resolution, or image generation/editing with up to four optional reference images.

Rebuild the graph after intentional edits to the builder:

```bash
python scripts/build_image_minimax_h3_image_manual_workflow.py
```

## Groups

| Group | Role |
|-------|------|
| *(ungrouped, left column)* | **Seed**, **Output size** — Set nodes publish width/height/seed to the rest of the graph |
| Review | **Review image** (pause before save) — image arrives via `Get_image` / `Set_image` bus from Sample |
| Input | **Prompt**, **Project** (optional), **H3 Image LoRAs**, optional **Picture 1–4** |
| Models & LoRAs | H3 loaders → **Apply LoRA Stack** → sigma shift |
| Sample | Conditioning, KSampler (6 steps, CFG 1), decode, preview |
| Save | Metadata chain (`prompt`, `seed`, `loras`, …) → **Resolve Generic Save Path** → **Save Image** (PNG metadata) |

Get/Set (KJNodes) buses keep wires inside each group instead of crossing the layout.

## Usage

### LoRAs

Use **H3 Image LoRAs** (node: **Manual Image LoRAs**): up to six ComfyUI LoRA files, optional **Extra** line for more `<lora:name:weight>` tags or manual trigger words. Triggers are read from each file’s metadata when present, then appended to the prompt that reaches **H3 conditioning**. LoRAs are applied to both MODEL and CLIP before sampling.

### Text to image

Leave reference `Load Image` nodes empty. Write a complete English description of the finished image in **Prompt** (see `prompts/llm/minimax_h3_image_t2i.md` or the `/minimax-h3-image-t2i` skill). Set **Output size** — default is 4 MP at 1:1; raise megapixels when VRAM allows (16 MP is the model’s sweet spot).

### With references

Load images on **Picture 1** (primary image to edit) through **Picture 4**. In the prompt, refer to them as `<Picture 1>`, `<Picture 2>`, and so on. Keep the VAE wired into conditioning so references anchor as latents. For edits that should match a source canvas, you can set width/height on the conditioning node to `0` and rely on Picture 1 sizing after reference scaling.

## Models

| Piece | Default filename |
|-------|------------------|
| DiT | `minimax/minimax_h3_image_pruned_int8_convrot.safetensors` |
| CLIP | `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors` (type `minimax`) |
| VAE | `minimax_h3_image_vae_fp16.safetensors` |

Swap to bf16 / int8_convrot variants from [Comfy-Org/MiniMax-H3-Image](https://huggingface.co/Comfy-Org/MiniMax-H3-Image) if your install uses different names.

## Sampling

| Setting | Value |
|---------|--------|
| Sampler | euler |
| Scheduler | simple |
| Steps | 6 |
| CFG | 1 |
| Denoise | 1 |

There is no negative prompt; describe what you want in the positive prompt only.

## Save

Profile **`minimax_h3_image`** (`config.yaml` → `save_minimax_h3_image`, default gallery `D:/ai_galleries3/minimax_h3_image`):

| Mode | Path | Filename |
|------|------|----------|
| `default` | gallery root | `{seed}.png` |
| `project` | `{project}/` | `{seed}.png` — set **Project (optional)** on the input group |
| `prompt` | gallery root | `{prompt_key}_{seed}.png` |

On **Resolve Generic Save Path**, switch **mode**, set **root** to override the gallery folder, or use **custom** path/filename templates when you extend the config.

Embedded PNG metadata includes at least **`prompt`** (after trigger append) and **`seed`**, plus **`loras`** summary and **`model`**.

### Manual save path (recommended for card-free graphs)

**Resolve Manual Image Save Path** builds `{gallery_root} / [optional subfolder] / filename.png`:

- **Profile** — `minimax_h3_image`, `krea2`, `moss`, or `illustrious` (selects `gallery_root` from `save_*` in `config.yaml`, e.g. `D:/ai_galleries3/minimax_h3_image`)
- **Root override** — optional absolute path replacing the config gallery root
- **Extra subfolder** — none, `YYYY-MM-DD`, or a custom string
- **Filename** — any combination of **datetime** (`YYYYMMDD_HHMMSS`), **seed**, and **custom name**, joined with **separator** (default `_`)

Wire **seed** when **include seed** is enabled. Connect **full_path** to **Save Image**.

## Requirements

- ComfyUI 0.45+ with built-in MiniMax H3 Image nodes
- **ComfyUI-ArtsyStages** for `ArtsyStages_BaseResolution`

## Agent / API queue (Cursor)

To generate from a written prompt without opening the UI:

1. Run ComfyUI locally (default API `http://127.0.0.1:8188`, or set `COMFYUI_URL`).
2. From the repo root:

```bash
python scripts/queue_gen_minimax_h3_image_manual.py --prompt-file my_prompt.txt --ratio 3:4 --megapixels 4 --wait
```

`--text-only` is the default: optional **Picture 1–4** nodes are disconnected so empty or edit-only filenames are not required. Pass `--reference-image` (ComfyUI input filename) to enable references.

Parameter manifest (node ids for automation): `gen_minimax_h3_image_manual.agent.json`. Cursor skill: **minimax-h3-image-agent**.