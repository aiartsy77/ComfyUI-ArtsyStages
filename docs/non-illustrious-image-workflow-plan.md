# Non-Illustrious image workflows — plan

Reference when adding a **base sampler** workflow for checkpoints other than Illustrious (Krea 2, MOSS, Flux family, MiniMax H3 Image, etc.). This is separate from the main Illustrious character pipeline in `workflows/sampler_polish_upscale_face_eye.json`, which already embeds many of these models as **upscale branches** only.

## Goals

- One **workflow per base model family** (or per checkpoint when wiring differs), not another monolithic multi-backend graph.
- Reuse ArtsyStages **cards and scene resolve** where helpful, but treat Illustrious card libraries as **fact donors**, not as the prompt dialect for the base model.
- A **minimal stage line** to start with:
  1. **Sampler** — txt2img (or model-specific equivalent) at chosen resolution.
  2. **Face detailer** — optional, **disable** when the subject is not a character face (objects, scenery, props, wide shots).
  3. **Upscaler** — **pixel / tile upscale without a generative checkpoint** (e.g. upscale model + Ultimate SD Upscale, or `ImageUpscaleWithModel`), not a second KSampler on another checkpoint.

Polish, eye detailer, Illustrious LoRA stacks, substrates, and multi-backend upscale groups stay on Illustrious workflows unless a model-specific workflow proves it needs them.

## Minimal pipeline (logical)

```mermaid
flowchart LR
  assembly[Scene / cards / prompt resolve]
  sampler[Base sampler]
  face[Face detailer optional]
  upscale[Upscaler no checkpoint]
  save[Save / review]

  assembly --> sampler --> face --> upscale --> save
```

### Bypass rules

| Stage | When enabled | When disabled |
|-------|----------------|---------------|
| Face detailer | Character portraits; framing includes a detectable face; you accept SDXL-style face inpaint | Locations, objects, vehicles, full-body from far away, abstract, no face in frame |
| Upscaler | Default on when you want print/large resolution | Quick previews, already at target size |

Use `ArtsyStages_StageControl` / `StageToggle` plus ComfyUI **group bypass** (Fast Groups Bypasser or equivalent) so one boolean skips the face group without rewiring.

Face output should **route through a switch**: when face is off, pass the sampler image directly to the upscaler input.

## Shared front matter (cards)

Illustrious YAML under `cards/illustrious/` stays unchanged. For non-Illustrious base samplers:

1. **Scene** — `ComposeScene` → `ResolveScene` (pose, perspective, expression, visibility) when the shot is character-like.
2. **Optional cards** — character, clothing, location for text extraction only.
3. **Prompt parts** — Prefer the same stripping rules as upscale backends in `build_backend_upscale_prompt_parts()` / `strip_parts_for_backend_upscale()` in `nodes/artsy_stages/prompts.py`: no substrate, style LoRAs, character triggers, or `<lora:…>` / `embedding:…` in the string sent to CLIP.
4. **Base prompt card** — Per-model YAML (new folder over time, e.g. `cards/<model_id>/` or reuse `cards/upscale/` templates as a starting point for **dialect**, not for “upscale only”). Upscale cards in `cards/upscale/` are a good prompt-style reference for Krea / MOSS / Flux / H3 **caption** wording.

OpenPose and Illustrious ControlNet are **out of scope** for the first Flux/Krea/MOSS base workflows unless a model-specific ControlNet exists.

## Model profile (checklist per checkpoint)

Before wiring ComfyUI, record a small profile (today partly duplicated in `nodes/artsy_stages/upscale_backends.py`; a dedicated `cards/profiles/` or doc table is fine until code catches up):

| Field | Example |
|-------|---------|
| `id` | `krea_2`, `flux_2_klein_9b`, `minimax_h3_image` |
| Loader | `CheckpointLoaderSimple` vs `UNETLoader` + `CLIPLoader` / `DualCLIPLoader` |
| VAE | From checkpoint vs separate `VAELoader` |
| Default resolution / snap | Multiple of 32; model-specific preferred aspect |
| CFG / steps / scheduler | From smoke tests; upscale branch defaults in `scripts/patch_sampler_upscale_backends.py` are **img2img** hints, not always valid for txt2img |
| Negative prompt | CLIP negative vs `ConditioningZeroOut` (common on Flux distilled) |
| Prompt dialect | Tags vs natural language (`cards/upscale/UPSCALE_*.yaml`) |
| LoRA on base | Usually none from Illustrious cards; optional model-native LoRA picker later |
| Face detailer MODEL/CLIP | See below — often **not** the same loader chain as the base sampler |

## Sampler stage — wiring patterns

### A. Single-checkpoint models (Krea 2, MOSS, Krea Turbo)

Pattern (txt2img):

- `CheckpointLoaderSimple` → MODEL, CLIP, VAE  
- Positive: `CLIPTextEncode` ← resolved prompt string  
- Negative: `CLIPTextEncode` or empty / short generic negative  
- `EmptyLatentImage` → `KSampler` (denoise 1.0) → `VAEDecode`  

Pattern matches what the repo already uses for Illustrious sampler groups; only checkpoint, CFG, and prompt text change.

**Good first workflow candidates:** Krea 2, MOSS — same graph shape, different widgets.

### B. Flux family (Dev, Flux 2 Klein variants)

Pattern (txt2img):

- `UNETLoader` + `DualCLIPLoader` or `CLIPLoader` (per your install)  
- Often `FluxGuidance` or equivalent on conditioning  
- Negative: `ConditioningZeroOut` instead of a literal negative prompt on distilled models (CFG ≈ 1)  
- `EmptyLatentImage` → `KSampler` → `VAEDecode`  

Reuse prompt style from `cards/upscale/UPSCALE_FLUX_*.yaml` (natural language + scene slots).

**Good first workflow candidates:** checkpoints you already use in upscale groups (`flux_2_klein_9b`, `flux_2_klein_base_9b`, etc.).

### C. MiniMax H3 Image

In `sampler_polish_upscale_face_eye.json`, H3 is wired as an **img2img / edit** branch: `ImageScale` → `MiniMaxH3ImageConditioning` + `MiniMaxH3SigmaShift` → `KSampler` with latent from the conditioning node, not plain `EmptyLatentImage` + `CLIPTextEncode`.

Implications for a **base** workflow:

- H3 Image is strongest when a **reference image** defines layout (edit, refine, or upscale-from-polish). Pure txt2img may require a blank or generic reference image through `MiniMaxH3ImageConditioning`; behavior is model-specific and must be smoke-tested before treating H3 as a default “empty canvas” sampler.
- Loader chain: `UNETLoader`, `CLIPLoader` (MiniMax / Qwen CLIP), dedicated VAE, sigma shift — do not copy the Krea checkpoint branch verbatim.

Treat H3 as its **own workflow template** (pattern C), not the same JSON as Krea/Flux pattern A/B.

## Face detailer stage

### What we use today

Illustrious pipelines use **ComfyUI Impact Pack** `FaceDetailer`: face detector (Ultralytics) + SAM + crop + `KSampler` inpaint with **externally wired** MODEL, CLIP, VAE, and a small face prompt (`FEMALE_FACE.yaml` / `ArtsyStages_EyeDetailSettings` patterns).

That is **not** tied to Illustrious semantically; it is tied to **SDXL-shaped** inpaint on detected face regions.

### Does face detail work with Krea / MOSS / Flux base?

| Base model | Practical approach |
|------------|-------------------|
| **Krea 2 / MOSS** | Reasonable to try FaceDetailer with the **same** checkpoint as the sampler, or a dedicated SDXL/Illustrious checkpoint for faces only. Same CKPT is simpler; quality may vary — compare in review. |
| **Flux** | Common pattern: base render on Flux, face pass with **SDXL or Illustrious** MODEL/CLIP on the FaceDetailer node (detectors still find faces on the Flux image). Using Flux inside FaceDetailer is less standard; prefer subsidiary SDXL for v1 workflows. |
| **MiniMax H3 Image** | **Do not** feed the H3 UNET/conditioning chain into FaceDetailer. H3 expects `MiniMaxH3ImageConditioning`; Impact FaceDetailer expects ordinary CLIP conditioning. For H3 base workflows, either **skip** face detail, or run FaceDetailer with a **fixed SDXL/Illustrious** face checkpoint while the image content came from H3. |

### Disable face detail (required)

- Expose **enabled** on the face group (widget + optional `ArtsyStages_ReviewImage` gate).
- When disabled: `sampler_image` → upscaler input unchanged.
- Document in workflow title: “Face off for locations / objects.”

Optional later: auto-disable when scene framing excludes face (`scene.framing.face` false) — not required for v1; manual toggle is enough.

## Upscaler stage (no checkpoint)

Means: **no second generative checkpoint** in this stage — only resolution increase / tile enhancement.

Typical building blocks already present in the main workflow:

- `UpscaleModelLoader` + `ImageUpscaleWithModel` and/or  
- `UltimateSDUpscale` / `UltimateSDUpscaleNoUpscale` with tile size from `ArtsyStages_ResolveTileSize`  

Inputs: image from sampler or face branch; target width/height from `ArtsyStages_BaseResolution` / `ResolveUpscaleTargetSize`.

Do **not** duplicate `UpscaleBackendControl` alternate checkpoints here; that belongs to Illustrious “generative upscale” or to a separate advanced workflow if needed later.

## Prompt resolution in the graph

Recommended bus names (KJ `Set`/`Get` or equivalent), aligned with the Illustrious workflow doc:

| Bus | Content |
|-----|---------|
| `scene` | Resolved `SCENE` |
| `base_parts` | Stripped `PROMPT_PARTS` |
| `sampler_prompt` | Filled string for base sampler encode |
| `sampler_image` | Base output |
| `face_image` | Face output (or copy of sampler when skipped) |
| `final_image` | After pixel upscale |
| `seed` | Shared seed |

Filling: model-specific base prompt YAML + `FillBasePrompt` with parts from `build_backend_upscale_prompt_parts()` (or a sibling helper if you add `include_trigger` flags later).

## Review and save

- Optional `ArtsyStages_ReviewImage` after sampler and/or after upscale.
- `ResolveSaveLabels` / `ResolveSavePath` / `SaveImage` with metadata: base `checkpoint` id, `face_enabled`, upscale recipe token without generative backend id.

## Suggested rollout order

1. **Template workflow** `workflows/image_<model_id>_face_upscale.json` — assembly + sampler + bypassable face + pixel upscale + save. (**Krea 2:** `workflows/image_krea_2_face_upscale.json`, built via `scripts/build_image_krea_2_workflow.py`.)  
2. **Smoke test** with stripped parts from one character + location; face on vs off.  
3. **Prompt card** under `cards/upscale/` or new `cards/<model>/sampler_prompt.yaml` if dialect differs from existing upscale YAML.  
4. **Companion `.md`** next to the JSON (like `sampler_polish_upscale_face_eye.md`) with node ids, bypass flags, and bus names — only after the graph stabilizes.

Priority checkpoints (your note):

| Model | Minimal 3-stage template | Notes |
|-------|---------------------------|--------|
| Krea 2 | Yes | Pattern A; face detail with same or SDXL ckpt |
| MOSS | Yes | Pattern A |
| Flux 2 Klein (9B / Base / 4B) | Yes | Pattern B; face via SDXL subsidiary recommended |
| MiniMax H3 Image | Separate template | Pattern C; face detail only via SDXL sidecar or off |

## Checklist: new base model workflow

Copy this section when adding another checkpoint.

- [ ] Profile row: loader types, VAE, CFG/steps, resolution, negative strategy  
- [ ] Prompt card YAML + fill path (strip Illustrious LoRAs/embeddings)  
- [ ] Workflow file name: `workflows/image_<id>_face_upscale.json`  
- [ ] Groups: `Assembly`, `Sampler`, `Face detail` (bypass), `Upscale`, `Save`, `Review`  
- [ ] Face bypass routes sampler → upscale  
- [ ] Face MODEL/CLIP documented (same ckpt vs Illustrious sidecar)  
- [ ] Upscale uses **no** generative checkpoint  
- [ ] Metadata tokens on save  
- [ ] Short `workflows/image_<id>_face_upscale.md` with buses and anchor node titles  
- [ ] Entry in root `README.md` workflow table  

## Relationship to existing code

| Piece | Reuse |
|-------|--------|
| `upscale_backends.py` | Checkpoint filenames, CFG defaults, prompt file map — **reference only** for profiles; base txt2img may differ from upscale img2img |
| `cards/upscale/*.yaml` | Prompt dialect for non-Illustrious text |
| `cards/illustrious/*` | Unchanged; facts for parts extraction |
| `scripts/patch_sampler_upscale_backends.py` | Reference for **img2img** upscale branches, not for new base workflow JSON |

## Open decisions (later)

- Per-model prompt cards under `cards/krea_2/` vs reusing upscale YAML for both sampler and img2img refine.  
- ArtsyStages node: `ResolveBaseSamplerPrompt(model_id, parts, scene)` to centralize strip + fill.  
- Auto face bypass from `scene.framing.face`.  
- Whether Krea Turbo gets its own minimal workflow or shares Krea 2 graph with a checkpoint widget.

---

**MiniMax H3 Image — direct answer:** A **FaceDetailer** step does not plug into H3 the same way as Krea or Flux. Use Impact face fix with an **SDXL/Illustrious subsidiary** checkpoint, or turn face detail off. H3 is still viable in a 3-stage workflow (sampler → optional SDXL face → pixel upscale), but the sampler group must follow the **H3 conditioning** pattern, not the standard `CheckpointLoaderSimple` txt2img pattern.