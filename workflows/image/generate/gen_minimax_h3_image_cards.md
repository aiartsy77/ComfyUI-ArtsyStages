# gen_minimax_h3_image_cards.json

**MiniMax H3 Image** cards workflow: YAML character / style LoRA / style prompt / checkpoint cards plus natural-language compose scene → H3 sample → review → save.

Rebuild the graph after intentional edits to the builder:

```bash
python scripts/build_image_minimax_h3_image_cards_workflow.py
```

Regenerate YAML cards from the local H3 LoRA library:

```bash
python scripts/generate_minimax_h3_image_cards.py
```

## Groups

| Group | Role |
|-------|------|
| Review | Leftmost. **Review Sampler** pauses on `Get_sampler_image`, then writes `reviewed_sampler_image` |
| Character scene composition | **Select MiniMax H3 Image Character**, **Compose Scene (Natural Language)**, **Resolve Scene (Natural Language)**, H3 base prompt card, extra detail, seed, output size, **Assemble Character Prompt (Natural Language)**, **Append LoRA Triggers** |
| Select checkpoint and styles | **Select MiniMax H3 Image Checkpoint Card**, sampler overrides, **Select MiniMax H3 Image Style LoRAs**, H3 style prompt card |
| Sample | **Load Checkpoint Card** (DiT / CLIP / VAE) → **Apply LoRA Stack** → **MiniMaxH3SigmaShift** → **MiniMaxH3ImageConditioning** → KSampler (euler / simple, 6 steps, CFG 1) → decode |
| Resolve file name and metadata and save | Generic metadata chain → **Resolve Generic Save Path** → **Save Image** |

Cross-group values use KJ `SetNode` / `GetNode`. Layout and naming: [image workflow layout](../../../docs/image-workflow-layout.md).

## Card folders

Under `cards/minimax_h3_image/` (see `config.yaml` `paths.*`):

| Folder | Purpose |
|--------|---------|
| `characters/` | Natural-language character cards + `models/loras/minimax_h3_image/characters/…` LoRAs; **Select MiniMax H3 Image Character** |
| `styles/` | Style LoRA cards (`models/loras/minimax_h3_image/style/…`); **Select MiniMax H3 Image Style LoRAs** |
| `style_prompts/` | Natural-language style phrases; **Load MiniMax H3 Image Style Prompt Card** |
| `base_prompts/` | Templates with `<style_prompt>`, `<perspective>`, and `<extra>` (male / female) |
| `checkpoints/` | H3 Image DiT checkpoint cards (`family: minimax_h3_image`, `loader: minimax_h3`) |

Pose, perspective, and expression cards are the shared natural-language libraries under `cards/generic/{poses,perspectives,expressions}`.

## Defaults

| Setting | Value |
|---------|--------|
| Character card | `elaine.yaml` (LoRA `Elaine_H3`, trigger `Elaine361`) |
| Base prompt card | `FEMALE_IMAGE.yaml` |
| Style prompt card | `photographic.yaml` |
| Style LoRAs | None selected |
| Compose scene | `HAND_ON_HIP` / `FRONT_FULL` / `CALM` |
| Checkpoint card | `minimax_h3_image_int8.yaml` |
| H3 sidecars | `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors` + `minimax_h3_image_vae_fp16.safetensors` |
| Sampler | From the card: 6 steps, CFG 1, `euler` / `simple`, denoise 1.0 |
| Resolution | 4 MP at 3:4 |
| Extra detail | Empty multiline |
| Save | Profile `minimax_h3_image`, mode `character`: `{gallery_root}/{character}/{tag}_{seed}.png` |

`{tag}` is checkpoint + first style LoRA + style prompt key + character LoRA.

**Select MiniMax H3 Image Style LoRAs** sets where style LoRA trigger tags land (`prepend prompt`, `prepend style prompt`, `append style prompt`, `append prompt`) via metadata on the `style_loras` `LORA_STACK`. **Assemble Character Prompt (Natural Language)** applies that placement; **Append LoRA Triggers** still adds character, location, and extra triggers (style triggers are skipped when placement is set).

## Models

| Piece | Default filename |
|-------|------------------|
| DiT | `minimax/minimax_h3_image_pruned_int8_convrot.safetensors` |
| CLIP | `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors` (type `minimax`) |
| VAE | `minimax_h3_image_vae_fp16.safetensors` |

A second checkpoint card, `minimax_h3_image_w4a8.yaml`, points at `minimax/minimax_h3_image_pruned_w4a8.safetensors`.

## Dependencies

- ArtsyStages (H3 cards, NL compose/resolve/assemble, LoRA stack, Seed, Resolution, checkpoint cards, Review, Save)
- KJNodes (`SetNode` / `GetNode`)
- ComfyUI 0.45+ with built-in MiniMax H3 Image nodes

Restart ComfyUI after pulling these nodes so the new H3 card pickers register.
