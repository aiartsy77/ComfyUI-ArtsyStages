# sampler_polish_upscale_face_eye.json — agent reference

Companion to the full ComfyUI workflow JSON (~30k lines). Use this for **structure and invariants**; use `scripts/patch_*.py` for **mechanical edits**. Node and link IDs **drift** when the graph is edited in ComfyUI—re-verify IDs in JSON or scripts before relying on them.

**Snapshot metadata** (regenerate when you make large graph changes):

| Field | Typical check |
|-------|-----------------|
| `last_node_id` | footer of JSON |
| `last_link_id` | footer of JSON |

---

## Purpose

End-to-end **character pipeline**: scene/cards → sampler → optional base polish → **upscale** (Illustrious SDXL **or** one of several alternate checkpoints) → upscale polish → face → eye → optional final upscale → save, with **per-stage review** toggles and metadata via ArtsyStages save nodes.

Smaller workflows in the same folder (`basic_example.json`, `sampler_upscale_face.json`) exercise subsets of this graph.

---

## ComfyUI groups (layout map)

| Group title | Role |
|-------------|------|
| Scene settings | Compose / resolve scene, overrides |
| Card selection | Character, clothing, location, archetype, style |
| Prompt assembly | Base prompt parts, substrates, style LoRAs, negatives |
| Stage controls | Enable/strength per stage + upscale backend combo |
| Sampler | Initial render + OpenPose |
| Base polish | Refine pass on sampler output |
| **Upscale Illustrious** | SDXL checkpoint, **Upscale Prompt Parts**, LoRA stack, encode, KSampler |
| **Upscale Krea 2** … **Upscale Flux 2 Klein Base 4B** | One group per non-Illustrious backend (bypassed when inactive) |
| **Upscale handling** | Shared bus: target size, backend prompt resolve, `Set_upscale_prompt` |
| Upscale polish | Second refine after upscale |
| Face detailer / Eye detailer | Detailer stages |
| Final upscale | Optional last resize/upscale |
| Review | Stage review UIs |
| Save | Path, labels, `ArtsyStages_SaveImage` |
| Group and node controllers | Fast Groups Bypasser: stage + backend group enables |

---

## KJNodes variable bus (`SetNode` / `GetNode`)

Cross-group wiring uses **named constants** (not long link chains across the canvas).

### Prompts and parts

| Constant | Role |
|----------|------|
| `image_base_prompt` | `BASE_PROMPT_CARD` for image-stage templates (e.g. `FEMALE_IMAGE.yaml`) |
| `face_base_prompt` | Face detailer base card |
| `base_parts` | Merged `PROMPT_PARTS` from main prompt assembly (used in several stages). `extra` keeps `<lora:…>` tags so later stages can load them; fill/encode still strips tags from prompt text |
| `sampler_parts` / `sampler_prompt` | Sampler-specific parts and filled prompt |
| `upscale_parts` | Published upscale-stage parts (setter exists; Illustrious path also builds parts locally in-group) |
| **`upscale_prompt`** | **Filled upscale positive string** for backends that read prompt via `Get_upscale_prompt` |
| `base_prompt_negative` / `negative` | Negative templates and resolved negative text |
| `style_prompt` / `style_selection` / `substrate_card` | Style and substrate |
| `fd_prompt` | Face detailer prompt helper |

### Scene and cards

| Constant | Role |
|----------|------|
| `scene` | Resolved `SCENE` |
| `character_card` / `clothing_card` | Card payloads |
| `seed` | Used widely (many `Get_seed`) |

### Stage images and review

| Constant | Role |
|----------|------|
| `sampler_image`, `base_polish_image`, `upscale_image`, `upscale_polish_image`, `face_image`, `eye_image`, `final_image` | Stage outputs |
| `reviewed_*` | Booleans from review nodes (gate progression) |

### Stage settings

Per-stage `*_settings`, `*_steps`, `*_denoise`, checkpoints, `upscale_factor`, `upscale_width` / `upscale_height`, etc. Pattern: **`Set_*` once** near assembly, **`Get_*` inside each stage group**.

---

## Stage pipeline (logical order)

```mermaid
flowchart LR
  assembly[Prompt assembly]
  sampler[Sampler]
  bp[Base polish]
  up[Upscale branch]
  uhp[Upscale polish]
  face[Face]
  eye[Eye]
  final[Final upscale]
  save[Save]

  assembly --> sampler --> bp --> up --> uhp --> face --> eye --> final --> save
```

Each stage uses the usual ArtsyStages pattern where applicable:

1. `ResolveStage` — combine controls + settings  
2. `BuildPromptParts` — parts + `LORA_STACK` + negative snippet  
3. `FillBasePrompt` / encoders — positive text  
4. `ScaleLoraStackWeights` (when stage char/clothing overrides are wired) → `ApplyLoraStack` — load LoRAs on model/CLIP  
5. KSampler + VAE → `Set_*_image` → optional `ReviewImage`

---

## Upscale: two positive-prompt paths

**Control:** `ArtsyStages_UpscaleBackendControl` (anchor id **282**) → `enabled`, `strength`, `backend` (normalized id string, e.g. `illustrious`, `moss`).

**Group bypass:** `ArtsyStages_UpscaleBackendFlags` (**401**) → one boolean per backend group (`group_illustrious`, `group_moss`, …). Wired into Group Controller(s); only the matching upscale group runs.

### Illustrious (SDXL group)

| Step | Node (anchor id) | Notes |
|------|------------------|--------|
| Parts + LoRAs | **68** `BuildPromptParts` “Upscale Prompt Parts” | `loras` → **71** `ApplyLoraStack` “Upscale LoRAs” |
| Fill template | **458** `FillBasePrompt` “Upscale Prompt” | Card from `Get_image_base_prompt` (**442**), parts from **68** |
| Encode | **72** CLIP encode “Upscale Prompt Encode” | Text from **458**, not from `upscale_prompt` bus |

LoRAs are applied on the **model/CLIP**, not left as `<lora:…>` tags in the encoded string (`fill_base_prompt` strips tags from text by design).

### Non-Illustrious backends (per-backend groups)

Each backend group typically:

- `Get_upscale_prompt` → per-group **`Upscale LoRAs …`** → CLIP encode  
- **`UpscaleBackendLoras`** applies LoRAs on MODEL/CLIP, outputs leftover **`extra`** trigger text, and appends that text to the positive prompt on a new line  
- Checkpoint/VAE/sampler tuned in `scripts/patch_sampler_upscale_backends.py`  
- Upscale prompt YAML under `cards/upscale/UPSCALE_*.yaml`

**Shared resolver (Upscale handling group):**

| Node (id) | Type | Role |
|-----------|------|------|
| **460** | `ResolveBackendUpscalePrompt` | Fills prompt from backend + cards/parts; writes bus via **338** `Set_upscale_prompt` |
| **204** / **205** | `Get_scene` / `Get_character_card` | Scene + character into resolver |
| **442** | `Get_image_base_prompt` | Required for **illustrious** branch inside resolver (image base card) |
| **68** | Upscale Prompt Parts | Parts into resolver (same source as Illustrious fill) |

**Invariants (code in `nodes/artsy_stages/upscale_backends.py`):**

- **`illustrious`:** Same filling as `FillBasePrompt` — full template slots, keep `embedding:…`, do **not** run `sanitize_backend_upscale_prompt`.  
- **Other backends:** `build_backend_upscale_prompt_parts` + backend YAML card + strip LoRA tags/embeddings from final string.

**Pick image / size:** `ResolveUpscaleTargetSize` (**347**), `PickUpscaleImage` (**348**) — feed alternate branches from polish output.

---

## ArtsyStages anchor index (titles → ids)

Ids are **hints**; search JSON by `title` or `Node name for S&R` after edits.

| id | Display title | Type |
|----|---------------|------|
| 1–9 | Scene / cards / base prompts | Compose, Load*, Build*, FillStage* |
| 50 | Resolve Sampler | `ResolveStage` |
| 67 | Resolve Upscale | `ResolveStage` |
| 68 | Upscale Prompt Parts | `BuildPromptParts` |
| 71 | Upscale LoRAs | `ApplyLoraStack` |
| 282 | Upscale Control | `UpscaleBackendControl` |
| 401 | (Upscale backend flags) | `UpscaleBackendFlags` |
| 347–348 | Upscale target size / pick image | `ResolveUpscaleTargetSize`, `PickUpscaleImage` |
| 458 | Upscale Prompt | `FillBasePrompt` |
| 460 | Backend Upscale Prompt | `ResolveBackendUpscalePrompt` |
| 338 | Set_upscale_prompt | KJ `SetNode` |

---

## Patch scripts (prefer over hand-editing links)

| Script | Use when |
|--------|----------|
| `scripts/patch_sampler_upscale_backends.py` | Add/repair **alternate upscale backend** groups, checkpoints, encodes |
| `scripts/patch_upscale_backend_loras.py` | Bootstrap shared backend LoRA apply nodes (superseded by per-group pickers) |
| `scripts/patch_per_backend_upscale_loras.py` | Add a **`UpscaleBackendLoras`** picker in each non-Illustrious upscale group |
| `scripts/patch_upscale_backend_lora_triggers.py` | Append each group’s LoRA **extra** text to the backend positive prompt |
| `scripts/patch_backend_upscale_prompt_cards.py` | Wire **460** to backend control, scene, character, **image_base_prompt**, upscale parts |
| `scripts/fix_upscale_backend_prompts.py` | Introduce backend resolver + `Set_upscale_prompt` / Illustrious rename (bootstrap) |
| `scripts/fix_upscale_backend_workflow.py` | Backend flags + control widget sync |
| `scripts/fix_user_upscale_backend_prompts.py` | Same as fixes for user’s ComfyUI copy path |

**Editing playbook:**

1. Change **node behavior** in `nodes/artsy_stages/*.py`.  
2. Change **graph wiring** via an existing or new `scripts/patch_*.py` (copy `add_link`, `node_by_id` helpers).  
3. Run script against `workflows/sampler_polish_upscale_face_eye.json`.  
4. Reload ComfyUI; smoke-test Illustrious + one alternate backend.  
5. Update **this file** if bus names, anchor ids, or invariants changed.

---

## Related project files

- Backend prompt YAML: `cards/upscale/UPSCALE_*.yaml`  
- Upscale backend definitions: `nodes/artsy_stages/upscale_backends.py`  
- Prompt fill / strip rules: `nodes/artsy_stages/prompts.py`  
- UI backend labels: `js/upscale_backend.js`

---

## Optional: refresh snapshot ids

```bash
python -c "import json; p='workflows/sampler_polish_upscale_face_eye.json'; d=json.load(open(p,encoding='utf-8')); print('last_node_id',d['last_node_id'],'last_link_id',d['last_link_id'])"
```

After large saves in ComfyUI, grep anchor titles (e.g. `"Backend Upscale Prompt"`) to confirm ids still match the table above.