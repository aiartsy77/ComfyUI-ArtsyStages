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

## Graph layout (ComfyUI canvas)

Messy graphs (overlapping groups, nodes on title bars, wires crossing the whole canvas) are avoidable. Treat layout as required whenever you touch a workflow.

### How to edit

| Approach | When |
|----------|------|
| `scripts/build_<name>_workflow.py` | Preferred for medium graphs; encodes positions, groups, and links |
| `scripts/patch_*.py` | Large Illustrious graph or surgical link/node changes |
| Hand-edit `.json` | Avoid except tiny one-off fixes; easy to break `last_link_id` and layout |

After rebuilding, run the builder and commit both the script and generated JSON. Update the stem `.md` **Groups** table and `*.agent.json` node ids when automation depends on them.

### Group columns (left → right)

Typical **generate** pipelines:

```text
[Review + globals] | Input | Models & LoRAs | Sample | [Upscale …] | Save
```

Not every workflow has every column. Rules:

- **Review** sits **before Save** (often leftmost group or left column). Pause/stop review nodes belong in a **Review** group, not inside Save.
- **Seed**, **Output size / Resolution**, and similar run-wide knobs may sit **ungrouped** in the left column next to Review when users tune them every run — do not hide them inside a large Input group unless the workflow already standardizes that.
- **Save** is usually the rightmost production group (metadata chain → resolve path → Save Image).

Separate groups with horizontal gap (~**120–200px** between `bounding` boxes). Do not reuse the same `bounding` for two groups.

### Padding and bounds

- **Title bar:** reserve ~**40–50px** at the top of each group before the first node’s `pos[1]`.
- **Inner padding:** ~**40px** between group edges and nodes; ~**60–80px** vertical gap between tall nodes when possible.
- **Sizing:** `bounding` = `[x, y, width, height]` must contain every node in that group (node `pos` + `size`) plus padding. Recompute bounds when adding nodes — do not only move nodes and leave a too-small group.
- **No overlap:** nodes in one group must not sit on another group’s title bar or extend outside their group’s rectangle.

### Get / Set buses (KJNodes)

Use **SetNode** at the **source** group (output side) and **GetNode** at each **consumer** group. Name the bus `Constant` consistently (e.g. `seed`, `width`, `prompt`, `image`, `image_approved`).

- **Goal:** no link lines crossing group boundaries.
- Collapse Set/Get nodes when they are only plumbing (`flags.collapsed`).
- Document bus names in the workflow `.md` when non-obvious.

Reference implementations:

- `scripts/build_image_minimax_h3_image_manual_workflow.py`
- `scripts/build_image_minimax_h3_image_character_sheet_workflow.py`
- `scripts/build_image_minimax_h3_image_cards_workflow.py` (Review leftmost + buses)

### Checklist before finishing a workflow change

1. Groups do not overlap; stage order reads left → right.
2. Every grouped node is inside its group `bounding` with title-bar clearance.
3. Cross-group data uses Set/Get, not long wires.
4. Review (if any) is wired before Save; Save does not bypass review.
5. Builder (or patch script) regenerated JSON; companion `.md` and `.agent.json` updated if needed.
