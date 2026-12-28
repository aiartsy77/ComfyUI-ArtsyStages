# image_krea_2_face_upscale.json

Basic **Krea 2** workflow: checkpoint card → text prompts → txt2img → optional face detail → optional pixel upscale → save. No Illustrious cards, scene compose, or LoRAs.

The current graph layout is hand-tuned. Rebuild only if you intend to replace it:

```bash
python scripts/build_image_krea_2_workflow.py
```

Generic save patch (already applied):

```bash
python scripts/patch_image_krea_2_generic_save.py
```

Checkpoint card patch (already applied):

```bash
python scripts/patch_image_krea_2_checkpoint_cards.py
```

Sampler / scheduler COMBO bridge (if `Get_sampler_name` → KSampler shows incompatible types):

```bash
python scripts/patch_image_krea_2_sampler_combo_bridge.py
```

## Groups

| Group | Role |
|-------|------|
| Prompts | Positive/negative text for sampler, face, and upscale; seed; resolution; checkpoint card + overrides; face/upscale booleans |
| Sampler | Load Checkpoint Card from `Get_checkpoint_card`, always on |
| Face detailer | Optional Impact face pass on the Krea checkpoint |
| Pixel upscale | Optional `ImageUpscaleWithModel` (no generative checkpoint) |
| Review | Review Sampler, Review Face, Review Final |
| Save | Generic metadata chain, then gallery path from those properties |

Cross-group values use KJ `SetNode` / `GetNode`. See [the workflow plan](../docs/non-illustrious-image-workflow-plan.md) for bus names.

## Toggles

| Boolean | When false |
|---------|------------|
| Face Enabled | Face detailer group bypasses; image passes through |
| Upscale Enabled | Pixel upscale group bypasses; image passes through |

The sampler has no enable switch.

## Defaults

| Setting | Value |
|---------|--------|
| Checkpoint card | `krea2/hyphoria_krea2.yaml` (`family` = `krea_2`, `loader` = `krea2`) |
| Krea sidecars | `qwen3vl_4b_fp8_scaled.safetensors` + `qwen_image_vae.safetensors` (see `config.yaml` `checkpoint_defaults`) |
| Sampler | From the card (Hyphoria: 8 steps, CFG 1, `er_sde` / `beta`), denoise 1.0 |
| Resolution | 832×1216 |
| Upscale model | `4x_foolhardy_Remacri.pth` |
| Sampler prompt | Natural-language sentence (Krea 2), not Danbooru tags |
| Sampler negative | Empty (CFG 1 ignores negatives) |
| Face prompt | Short natural-language close-up that restates face details from the sampler prompt; FaceDetailer does not see the sampler text. CFG 3. |

Pixel upscale does not read the upscale prompt widgets yet.

Save writes PNG metadata from the property chain (`model`, `checkpoint`, `seed`, prompts, toggles, size). Path is `{model}/{seed}.png` under `save.gallery_root`. Add more `Add Save Property` nodes to record extra fields. Illustrious workflows still use Resolve Save Labels / Resolve Save Path.

## Dependencies

- ArtsyStages (Seed, Resolution, checkpoint cards, Review, Save)
- KJNodes (`SetNode` / `GetNode`)
- ComfyUI Impact Pack (`FaceDetailer`, detectors, SAM)
- Fast Groups Bypasser / Group Controller
