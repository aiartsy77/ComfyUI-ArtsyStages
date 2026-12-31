# Non-Illustrious image workflows

Use this when adding a **composed generate** workflow for a checkpoint other than Illustrious (Krea 2, MOSS, Flux, MiniMax H3 Image, and so on). Keep each model in its own workflow. Do not grow `gen_illustrious_cards_polish_upscale_face_eye.json` into a universal generator. Naming and folders: [image workflow layout](image-workflow-layout.md).

## Rules

- **No scene composition.** No `ComposeScene`, `ResolveScene`, pose, perspective, or expression cards.
- **No Illustrious scene compose.** No character, clothing, location, pose, perspective, or expression cards.
- **Checkpoint cards are required.** Pick a YAML checkpoint card, optionally override sampler settings, then load MODEL/CLIP/VAE from the card.
- **Model-native cards only.** Krea 2 workflows use YAML under `cards/krea2/` (checkpoints, base prompts, style prompts, style LoRAs)—not `cards/illustrious/…`.
- **Prompts are natural language.** Krea 2 wants sentences, not Danbooru tags (`masterpiece`, `1girl`, `best quality`). Prefer base + style prompt cards and a scene-detail widget over one giant multiline sampler prompt.
- **Sampler is always on.** Do not add a sampler enable toggle.
- **Face and upscale are optional.** Each uses a simple boolean. No stage strength yet.
- **Groups talk through KJ `SetNode` / `GetNode`.** Do not wire long links across groups.
- **Review group is required.** It holds the review nodes for sampler, face, and final image.
- **Upscale has no extra generative checkpoint.** Pixel or tile upscale only.

## Pipeline

```text
Prompt assembly + Prompts / settings
    → Sampler (+ optional style LoRAs on MODEL/CLIP)
    → Review sampler
    → Face detailer (optional)
    → Review face
    → Pixel upscale (optional)
    → Review final
    → Save
```

Turn face off for objects, scenery, and shots with no face. Turn upscale off for previews.

## Groups

| Group | Contents |
|-------|----------|
| Prompt assembly | Krea 2 base + style prompt card pickers, scene-detail text, **Assemble Simple Prompt Parts**, **Fill Base Prompt**, `Set_sampler_prompt` |
| Prompts | Face/upscale text, negatives, seed, resolution, face/upscale booleans, checkpoint card + override, Group Controller, remaining `Set_*` buses |
| Sampler | `Get_checkpoint_card`, **Load Checkpoint Card**, optional **Select Krea 2 Style LoRAs** + **Apply LoRA Stack**, encode, sample, `Set_sampler_image` |
| Face detailer | `Get_*` model and prompts, detectors, `FaceDetailer`, `Set_face_image` |
| Pixel upscale | `Get_reviewed_face_image`, upscale model, `ImageUpscaleWithModel`, `Set_final_image` |
| Review | Review nodes only: sampler, face, final. Each writes `reviewed_*` |
| Save | `Get_reviewed_final_image`, generic metadata chain, save path/image |

`Set_face_image` and `Set_final_image` sit **outside** the bypassed groups so the bus stays valid when a stage is off. Group bypass on Face detailer / Pixel upscale must pass the incoming image through.

## Bus names

| Name | Type |
|------|------|
| `sampler_prompt` / `sampler_negative` | STRING |
| `face_prompt` / `face_negative` | STRING |
| `upscale_prompt` / `upscale_negative` | STRING |
| `seed` | INT |
| `width` / `height` | INT |
| `face_enabled` / `upscale_enabled` | BOOLEAN |
| `checkpoint_card` | CHECKPOINT_CARD |
| `checkpoint` | STRING |
| `steps` | INT |
| `cfg` | FLOAT |
| `sampler_name` / `scheduler` | STRING |
| `model` / `clip` / `vae` | MODEL / CLIP / VAE |
| `sampler_image` | IMAGE |
| `reviewed_sampler_image` | IMAGE |
| `face_image` | IMAGE |
| `reviewed_face_image` | IMAGE |
| `final_image` | IMAGE |
| `reviewed_final_image` | IMAGE |

Pixel upscale currently ignores `upscale_prompt` / `upscale_negative`. Keep the widgets so a later tiled refine can use them without changing the Prompts group.

## Sampler wiring

**Checkpoint models (Krea 2, MOSS):** `Get_checkpoint_card` → **Load Checkpoint Card** → encode ← `Get_sampler_prompt` / `Get_sampler_negative` → `EmptyLatentImage` → `KSampler` (steps/CFG/sampler/scheduler from the card bus) denoise 1.0 → `VAEDecode`.

Krea 2 sample prompts should read as one or two plain sentences: medium, subject, clothing, setting, light. At CFG 1 the sampler negative has little effect; leave it empty unless a later card raises CFG. FaceDetailer encodes its own prompt and does not see the sampler text, so the face prompt should restate the face details rather than say “the same person”. The first Krea workflow still uses CFG 3 on FaceDetailer, so a short face negative can stay.

**Flux:** `UNETLoader` + CLIP loader. Distilled models often use `ConditioningZeroOut` instead of a literal negative.

**MiniMax H3 Image:** own template. Use `MiniMaxH3ImageConditioning`, not plain CLIP txt2img. Do not feed the H3 chain into `FaceDetailer`.

The cards generate graph is `workflows/image/generate/gen_minimax_h3_image_cards.json`. It uses H3-native YAML under `cards/minimax_h3_image/` plus the shared natural-language compose / resolve / assemble nodes and generic pose, perspective, and expression cards. Groups are Review (leftmost), Character scene composition, Select checkpoint and styles, Sample, and Save. Notes: `workflows/image/generate/gen_minimax_h3_image_cards.md`.

## Face detailer

Impact `FaceDetailer` plus a face detector and SAM. Wire MODEL/CLIP/VAE from the bus.

| Base model | Face pass |
|------------|-----------|
| Krea 2 / MOSS | Same checkpoint is fine for a first workflow |
| Flux | Prefer an SDXL/Illustrious sidecar on FaceDetailer |
| MiniMax H3 Image | Off, or SDXL/Illustrious sidecar only |

## Save (generic metadata chain)

Illustrious workflows use **Resolve Save Labels** and **Resolve Save Path**: they derive folder tokens from character, wardrobe, style, stage settings, and recipe tags in `config.yaml`. Non-Illustrious workflows do **not** use those nodes.

Instead, build a **SAVE_LABELS** payload by chaining ArtsyStages save nodes. Each **Add Save Property** adds or replaces one metadata field. **Save Image** writes those fields as PNG text chunks.

### Node chain

```text
Empty Save Labels
    → Add Save Property (model)
    → Add Save Property (checkpoint)
    → Add Save Property (seed)        ← integer from Get_seed
    → … more properties …
    → Resolve Generic Save Path       ← save_krea2 modes, or custom path / filename templates
    → Save Image                      ← image + full_path + labels
```

Wire the **last** `labels` output to both **Resolve Generic Save Path** and **Save Image** (`labels` input). Wire **Get_reviewed_final_image** to **Save Image** `images`.

### Payload shape

Generic labels are a dict with a `properties` map: lowercase snake_case keys → string values (bools become `true` / `false`). Example keys:

| Property | Typical source | Used for |
|----------|----------------|----------|
| `model` | widget on **Add Save Property** | Metadata (`krea_2`, `moss`, `flux_…`) |
| `checkpoint` | `Get_checkpoint` from the resolved card | `{tag}` + metadata |
| `character` | **Select Krea 2 Character** `character` | Path / filename + metadata |
| `character_lora` | **Select Krea 2 Character** `character_lora` | `{tag}` + metadata |
| `style_lora` | **Select Krea 2 Style LoRAs** `style_lora` (first selected) | `{tag}` + metadata |
| `style_prompt` | **Load Krea 2 Style Prompt Card** `id` | `{tag}` + metadata |
| `seed` | `Get_seed` → **integer** input | Path + metadata |
| `width` / `height` | `Get_width` / `Get_height` | Metadata |
| `sampler_prompt` / `sampler_negative` | `Get_*` → **text** input | Metadata |
| `face_enabled` | `Get_face_enabled` → **flag** input | Metadata |
| `face_prompt` / `face_negative` | `Get_*` → **text** | Metadata |
| `upscale_enabled` | `Get_upscale_enabled` → **flag** | Metadata |
| `upscale_prompt` / `upscale_negative` | `Get_*` → **text** | Metadata (upscale may not use prompts yet) |

Add more **Add Save Property** nodes anywhere in the chain for anything you want in the file (e.g. `steps`, `cfg`, `workflow_id`). Keys must match `^[a-z][a-z0-9_]*$`.

**Add Save Property** value sources (first connected input wins over the widget): `text` (STRING), `integer` (INT), `number` (FLOAT), `flag` (BOOLEAN), else the multiline **value** widget.

### Path templates

**Resolve Generic Save Path** reads modes from `config.yaml` → `save_krea2` when **profile** is `krea2`. Mode templates may use only `{character}`, `{seed}`, and `{tag}`. `{tag}` is built from checkpoint stem, first style LoRA, style prompt key, and character LoRA.

- **profile:** `krea2`
- **mode:** `character` (also `collection`, `catalog`, `explore`, or `custom`)
- **path / filename:** used when mode is `custom`
- **root:** empty → `save_krea2.gallery_root`

Resolved `character` example: `D:/ai_galleries3/krea2/character/jenna361/hyphoria_krea2_int8_convrot_pure_pixar_3d_pixar3d_jenna361_12345.png`. Unknown `{tokens}` in a custom template raise an error at run time.

Illustrious **Resolve Save Path** reads `save_illustrious` instead.

### Illustrious pipelines

Keep **Resolve Save Labels** / **Resolve Save Path** on `gen_illustrious_cards_polish_upscale_face_eye.json` and other card-driven workflows. **Save Image** supports both payload styles.

### Krea template

`workflows/image/generate/gen_krea_2_cards_face_upscale.json` is patched with the full property chain above. Re-apply after manual edits if needed:

```bash
python scripts/patch_image_krea_2_generic_save.py
python scripts/patch_image_krea_2_save_modes.py
python scripts/patch_image_krea_2_prompt_assembly.py
```

Hand-tuned layout: prefer the patch scripts over rebuilding from `scripts/build_image_krea_2_workflow.py` unless you intend to replace positions.

### Krea 2 prompt assembly (shared nodes)

These nodes are **not** Krea-specific; wire them for any simple card-driven natural-language workflow:

| Node | Role |
|------|------|
| **Load Krea 2 Base Prompt Card** / **Load Krea 2 Style Prompt Card** | Read YAML from `cards/krea2/base_prompts` and `cards/krea2/style_prompts` (separate path keys from Illustrious loaders). |
| **Assemble Simple Prompt Parts** | Maps style prompt card → `<style_prompt>` and scene text → `<extra>` without scene compose. |
| **Select Krea 2 Character** → **Assemble Character Prompt (NL)** | Optional character card from `cards/krea2/characters`; merged character LoRA on `loras` output. Trait YAML and clothing inputs override card fields when connected. |
| **Assemble Character Prompt (Natural Language)** | Character card and/or trait YAML + outfit + pose/perspective/expression from **Resolve Scene (NL)**; optional location card and style `LORA_STACK` → image `prompt`, `face_prompt`, and merged `loras` (character + location background LoRA + style LoRAs + `<lora:…>` tags from the **extra** widget only, with empty stack triggers) for **Apply LoRA Stack**. Full-body shots keep footwear in the clothing text. Footwear is left out when the perspective crops the feet (cowboy shot, close-up, portrait, waist-up, medium shot). When the base template contains `<perspective>`, that shot text is filled first and is not repeated in `<extra>`. |
| **Fill Base Prompt** | Replaces `<style_prompt>`, `<extra>`, and other known placeholders in the base template. |
| **Select Krea 2 Style LoRAs** → **Assemble Character Prompt (NL)** `style_loras` | Style LoRA cards from `cards/krea2/styles`; merged on the assemble `loras` output, then **Apply LoRA Stack** on MODEL/CLIP before encode. |
| **Select Krea 2 Location** → **Assemble Character Prompt (NL)** | Location cards from `cards/krea2/locations`; **None** is the default and means no location prompt or background LoRA. Wire `location_card` + `location` text; background LoRA is included on the assemble `loras` output. |
| **Build Character Traits** | Flat YAML (`eyes`, `skin`, `hair_*`, `bangs`, `beautifully_styled`, `breast_size`) — catalog keys, not danbooru tags. Each dropdown defaults to **passthrough** (keep the character card value); only non-passthrough fields override the card in **Assemble Character Prompt (NL)**. |
| **Assemble Character (Natural Language)** | YAML → short appearance sentences for scene `<extra>` or face/upscale widgets. Same node for Krea 2, MOSS, Flux, MiniMax H3, etc. |
| **Compose Scene (Natural Language)** / **Resolve Scene (Natural Language)** | Combo picker over `cards/generic/{poses,perspectives,expressions}` (YAML with NL `prompt` fields). Same UX as Illustrious compose; no LoRA/OpenPose. |
| **Load Generic * Card** | Optional single-card loaders for the generic scene libraries. |

Wire **Build Character Traits** `character_yaml` → **Assemble Prompt (NL)**; **Build Outfit** → **Assemble Outfit (NL)** → `clothing`; **Compose Scene (NL)** → **Resolve Scene (NL)** → `pose`, `perspective`, `expression`; load base (+ optional face base) and style cards. Use `face_prompt` on FaceDetailer. **Assemble Character (NL)** is optional if you only pass YAML into assemble.

Regenerate generic scene cards from Illustrious (skipping LoRA/OpenPose poses):

```bash
python scripts/migrate_illustrious_to_generic_scene_cards.py
```

Base templates use markers such as `<style_prompt>`, `<perspective>`, and `<extra>`. Style triggers stay in LoRA cards, not in CLIP text.

## Checkpoint cards

Use this for every non-Illustrious workflow that loads a checkpoint (Krea 2, MOSS, and later Flux cards with the same schema). **Krea 2** checkpoint YAML lives under `cards/krea2/checkpoints/` (`paths.checkpoint_cards` in `config.yaml`). Later families can use `cards/<family>/checkpoints/`. The picker is the same compact card UI as Illustrious cards.

### Card YAML

```yaml
id: "hyphoria_krea2"
name: "Hyphoria Krea2"
family: "krea_2"
loader: "checkpoint"
checkpoint: "krea2/hyphoria_krea2_int8_convrot.safetensors"
sampler: "er_sde"
scheduler: "beta"
cfg: 1.0
steps: 8
tags: []
notes: ""
```

- `family` filters the picker (`krea_2`, later `moss`, `flux_2_klein_9b`, …).
- `loader: checkpoint` means **Load Checkpoint Card** uses ComfyUI `CheckpointLoaderSimple` for all-in-one SDXL-style files.
- `loader: krea2` means the card points at a **DiT-only** file under `models/checkpoints` plus shared `text_encoder` (`models/text_encoders`, CLIP type `krea2`) and `vae` (`models/vae`, usually `qwen_image_vae.safetensors`). Civitai “Krea 2 checkpoint” downloads are often DiT-only; they do not include CLIP.
- `checkpoint` is the path under ComfyUI `models/checkpoints`.
- `text_encoder` and `vae` are optional when `family: krea_2`; defaults come from `config.yaml` → `checkpoint_defaults.krea_2`.
- `sampler`, `scheduler`, `cfg`, and `steps` are the ideal defaults for that file.

Template: `templates/checkpoints/checkpoint_card.yaml`. Config path: `paths.checkpoint_cards` (default `/cards/checkpoints`).

### Nodes (reusable)

| Node | Group | Role |
|------|--------|------|
| **Select Checkpoint Card** | Prompts | Picker. Set `family` on the node (`krea_2` on the Krea workflow). Outputs `CHECKPOINT_CARD`. |
| **Override Checkpoint Settings** | Prompts | One boolean + input each for sampler, scheduler, CFG, and steps. Off = use the card. Outputs resolved card plus `steps`, `cfg`, `sampler_name`, `scheduler`, `checkpoint`. |
| **Load Checkpoint Card** | Sampler | `Get_checkpoint_card` → MODEL / CLIP / VAE. Reuse for MOSS and other all-in-one checkpoints. |

### Bus wiring

```text
Select Checkpoint Card
    → Override Checkpoint Settings
        → Set_checkpoint_card
        → Set_steps / Set_cfg / Set_sampler_name / Set_scheduler
        → Set_checkpoint
Sampler: Get_checkpoint_card → Load Checkpoint Card
KSampler: Get_steps / Get_cfg / Get_sampler_name / Get_scheduler → **String to Sampler Name** / **String to Scheduler** (bus is STRING; KSampler widget inputs are COMBO)
Save: Get_checkpoint → Add Save Property (checkpoint)
```

Do not hard-code `CheckpointLoaderSimple` filenames on these workflows. Put new checkpoints in a card so the override node and loader stay shared.

Krea 2 checkpoint cards in `cards/krea2/checkpoints/`: Hyphoria, official Turbo, Krexplicit, Luxurious cartoon, Moody Mix V8.

Krea 2 style LoRA cards mirror files under ComfyUI `models/loras/krea2/style/` (Pixar, Pure Pixar 3D, 3D Fairytales, 3D Render, General Butch, Hentai Studio Quality, Jamaican Pit Style, Milk Factory Style, Pooxy Style, SleepyGimp Comic Style, Tell Style).

## Checklist

Copy this when adding a model.

- [ ] File: `workflows/image/generate/gen_<id>_cards_face_upscale.json`
- [ ] Groups: Prompt assembly, Prompts, Sampler, Face detailer, Pixel upscale, Review, Save
- [ ] No Illustrious scene compose; use model-native card folders under `cards/<family>/`
- [ ] Checkpoint card picker + override in Prompts; family set for this model
- [ ] Sampler loads MODEL/CLIP/VAE with **Load Checkpoint Card** from `Get_checkpoint_card`
- [ ] KSampler steps/CFG/sampler/scheduler come from the override outputs on the bus
- [ ] Sampler positive from cards + scene text (Krea 2: base/style prompt cards + Fill Base Prompt); face/upscale text widgets as needed
- [ ] Sampler always on
- [ ] Face and upscale: boolean only
- [ ] All cross-group data on `Set` / `Get`
- [ ] Review group with sampler, face, and final review nodes
- [ ] Save: metadata chain per [Save (generic metadata chain)](#save-generic-metadata-chain); Krea 2 uses `save_krea2` modes and `{character}` / `{tag}` / `{seed}`
- [ ] Upscale uses no extra generative checkpoint
- [ ] Companion `.md` with bus names and defaults
- [ ] README workflow table entry

## Current template

Krea 2: `workflows/image/generate/gen_krea_2_cards_face_upscale.json`  
Rebuild: `python scripts/build_image_krea_2_workflow.py`  
Notes: `workflows/image/generate/gen_krea_2_cards_face_upscale.md`
