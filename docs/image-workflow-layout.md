# Image workflow layout

Image workflows live under `workflows/image/` and are split by **intent**, then named by **prompt source**.

## Folders

| Folder | Use when |
|--------|----------|
| `workflows/image/generate/` | The graph creates a new image from a prompt (empty latent / txt2img). Later polish, upscale, and face/eye stages stay here. |
| `workflows/image/edit/` | The graph starts from an existing image: inpaint, resample at any denoise, or a reference edit (clothing, background, pose, and similar). |
| `workflows/image/examples/` | Demo and node-test graphs. Production pipelines do not go here. |

`workflows/audio/` and `workflows/video/` stay at the media level beside `workflows/image/`.

## Filename

Keep the intent prefix on the filename so copies in ComfyUI still show generate vs edit.

```text
<intent>_<model>_<prompt-source>[_<task-or-stages>].json
```

| Token | Values |
|-------|--------|
| intent | `gen` or `edit` |
| model | `illustrious`, `krea_2`, `moss`, `minimax_h3_image`, … |
| prompt source | `cards` (prompt assembled from cards and settings) or `manual` (user types the sampler prompt) |
| generate suffix | stage list, e.g. `face_upscale`, `polish_upscale_face_eye` |
| edit suffix | method: `inpaint`, `resample`, `reference` |

A free-text extra field on a card workflow still counts as `cards`. Use `manual` when the prompt box is the source of truth.

Companion `.md` files use the same stem as the JSON. Save metadata `workflow_id` should match that stem.

## Examples

```text
workflows/image/generate/gen_illustrious_cards_polish_upscale_face_eye.json
workflows/image/generate/gen_krea_2_cards_face_upscale.json
workflows/image/generate/gen_krea_2_manual.json
workflows/image/generate/gen_minimax_h3_image_cards.json
workflows/image/generate/gen_minimax_h3_image_manual_character_sheet.json
workflows/image/edit/edit_krea_2_manual_inpaint.json
workflows/image/edit/edit_illustrious_manual_resample.json
workflows/image/edit/edit_minimax_h3_image_manual_reference.json
```

Composed edit is allowed: cards can fill what to change while the user still supplies a source image, for example `edit_krea_2_cards_inpaint.json`.

## Adding a workflow

1. Choose `generate` or `edit` from how the graph starts.
2. Choose `cards` or `manual` from where the main prompt comes from.
3. Put the JSON in the matching folder with the filename formula above.
4. Update the README workflow table and any patch scripts that target that file.
5. Keep each model family in its own workflow. Do not grow the Illustrious multi-stage graph into a universal generator.
