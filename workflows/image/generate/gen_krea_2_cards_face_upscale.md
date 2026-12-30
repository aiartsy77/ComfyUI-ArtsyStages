# gen_krea_2_cards_face_upscale.json

**Krea 2** workflow: Krea 2 YAML cards (base prompt, style prompt, style LoRA, checkpoint) → txt2img → optional face detail → optional pixel upscale → save. No Illustrious scene compose.

The current graph layout is hand-tuned. Rebuild only if you intend to replace it:

```bash
python scripts/build_image_krea_2_workflow.py
```

Patches (re-apply after manual link surgery):

```bash
python scripts/patch_image_krea_2_generic_save.py
python scripts/patch_image_krea_2_save_modes.py
python scripts/patch_image_krea_2_checkpoint_cards.py
python scripts/patch_image_krea_2_sampler_combo_bridge.py
python scripts/patch_image_krea_2_face_detailer_scheduler.py
python scripts/patch_image_krea_2_face_detailer_skin_tune.py
python scripts/patch_image_krea_2_prompt_assembly.py
```

## Groups

| Group | Role |
|-------|------|
| Prompt assembly | Krea 2 base + style prompt cards, scene text, **Assemble Simple Prompt Parts**, **Fill Base Prompt** → `Set_sampler_prompt` |
| Prompts | Sampler/face/upscale negatives; face/upscale positives; seed; resolution; checkpoint card + overrides; booleans |
| Sampler | Checkpoint load → **Select Krea 2 Style LoRAs** → **Apply LoRA Stack** → encode + KSampler |
| Face detailer | Optional Impact face pass on the lora-applied checkpoint |
| Pixel upscale | Optional `ImageUpscaleWithModel` (no generative checkpoint) |
| Review | Review Sampler, Review Face, Review Final |
| Save | Generic metadata chain, then gallery path from those properties |

Cross-group values use KJ `SetNode` / `GetNode`. See [the workflow plan](../../../docs/non-illustrious-image-workflow-plan.md) for bus names and shared nodes. Layout and naming: [image workflow layout](../../../docs/image-workflow-layout.md).

## Card folders

Under `cards/krea2/` (see `config.yaml` `paths.*`):

| Folder | Purpose |
|--------|---------|
| `checkpoints/` | Krea 2 DiT checkpoint cards (`family: krea_2`) |
| `base_prompts/` | Templates with `<style_prompt>` and `<extra>` (male / female / object) |
| `style_prompts/` | Natural-language style phrases |
| `styles/` | Style LoRA cards (`models/loras/krea2/style/…`) |
| `locations/` | Location prompts + optional background LoRAs (`models/loras/krea2/background/…`); **Select Krea 2 Location** (`None` = no location) |
| `characters/` | Natural-language character cards + `models/loras/krea2/characters/…` LoRAs; **Select Krea 2 Character** → **Assemble Character Prompt (NL)** |

## Toggles

| Boolean | When false |
|---------|------------|
| Face Enabled | Face detailer group bypasses; image passes through |
| Upscale Enabled | Pixel upscale group bypasses; image passes through |

The sampler has no enable switch.

## Defaults

| Setting | Value |
|---------|--------|
| Checkpoint card | `hyphoria_krea2.yaml` (`family` = `krea_2`, `loader` = `krea2`) |
| Base prompt card | `FEMALE_IMAGE.yaml` |
| Style prompt card | `pixar3d.yaml` |
| Style LoRAs | None selected (add via **Select Krea 2 Style LoRAs** in Sampler) |
| Krea sidecars | `qwen3vl_4b_fp8_scaled.safetensors` + `qwen_image_vae.safetensors` (see `config.yaml` `checkpoint_defaults`) |
| Sampler | From the card (Hyphoria: 8 steps, CFG 1, `er_sde` / `beta`), denoise 1.0 |
| Resolution | 832×1216 |
| Upscale model | `4x_foolhardy_Remacri.pth` |
| Scene detail | Multiline widget feeding `<extra>` in the base prompt template |
| Sampler negative | Empty (CFG 1 ignores negatives) |
| Face prompt | Short natural-language close-up; FaceDetailer does not see the sampler text. Face negative should list skin artifacts to avoid (freckles, pores, etc.). |
| Face detailer | **Not** the main sampler: use `euler` / `normal`, denoise ~0.12, guide/max 768, `force_inpaint` off. Main pass can stay `er_sde` / `beta`. CFG follows the checkpoint bus (1.0 for Hyphoria). |

Pixel upscale does not read the upscale prompt widgets yet.

Save writes PNG metadata from the property chain (`model`, `checkpoint`, `seed`, `character`, `character_lora`, `style_lora`, `style_prompt`, prompts, toggles, size). **Resolve Generic Save Path** uses `save_krea2` modes. Default `character` mode writes `{gallery_root}/character/{character}/{tag}_{seed}.png`, where `{tag}` is checkpoint + first style LoRA + style prompt key + character LoRA.

## Dependencies

- ArtsyStages (cards, prompt assembly, LoRA stack, Seed, Resolution, checkpoint cards, Review, Save)
- KJNodes (`SetNode` / `GetNode`)
- ComfyUI Impact Pack (`FaceDetailer`, detectors, SAM)
- Fast Groups Bypasser / Group Controller