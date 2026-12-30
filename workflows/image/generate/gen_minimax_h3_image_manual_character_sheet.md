# gen_minimax_h3_image_manual_character_sheet.json

**MiniMax H3 Image** workflow for a square six-panel character reference sheet. Copied from `gen_minimax_h3_image_manual`, with sheet prompt fields, optional reference pictures, review-before-save, and a `character_sheets` save folder.

Rebuild the graph after intentional edits to the builder:

```bash
python scripts/build_image_minimax_h3_image_character_sheet_workflow.py
```

Restart ComfyUI after updating the pack so **Character Sheet Prompt** is registered.

## Layout

The finished image is **1:1**. Inside it, **two rows and three columns** of **2:3** panels:

| Row | Column 1 | Column 2 | Column 3 |
|-----|----------|----------|----------|
| 1 | Front portrait | Three-quarter portrait | Left profile |
| 2 | Full body front | Full body back | Accessories flat-lay, or footwear close-up |

Default size is **12 MP** at **1:1**, about **3456×3456**. Each panel is then roughly **1150×1730**. That is a good working size for a six-panel sheet. **16 MP** (about 4000×4000) gives more face and clothing detail if VRAM allows.

## Groups

| Group | Role |
|-------|------|
| Sheet prompt | **Character Sheet Prompt**, assembled prompt preview, seed, project, output size, LoRAs |
| References | Optional **Picture 1–4**. Any reference image is fine |
| Models & LoRAs | H3 loaders → **Apply LoRA Stack** → sigma shift |
| Sample | Conditioning, KSampler (6 steps, CFG 1), decode |
| Review | **Review Image** in `pause` so you can check panel consistency before save |
| Save | Metadata chain → `character_sheets` folder → **Save Image** |

KJ `Set` / `Get` buses carry values between groups so wires do not run across the canvas.

## Character Sheet Prompt

Fill the fields; the node writes the full H3 paragraph.

| Field | Use |
|-------|-----|
| `subject` | `woman` or `man` (pronouns) |
| `reference_mode` | How many Picture loaders are filled, in order: `none`, `picture_1`, `picture_1_2`, `picture_1_2_3`, `picture_1_2_3_4` |
| `appearance` | Face, hair, body |
| `clothing` | Garments |
| `footwear` | Always fill this, even when a crop hides the shoes |
| `accessories` | Jewelry and small items |
| `expression_front` / `expression_angle` / `expression_profile` | Portrait expressions |
| `sixth_panel` | `accessories` or `footwear` |
| `unseen_parts` | Anything a reference crop does not show |
| `overrides` | Replace a reference detail, such as hair color or one garment |
| `style` / `extra` | Medium and one-off sentences |
| `reference_notes` | Optional: say what each Picture is for |
| `override_prompt` | If filled, this text is sent instead of the assembled prompt |

Picture 1–4 are not tied to identity, clothing, or footwear. Load whatever references you have, in order, and set `reference_mode` to that count. Use `reference_notes` when a picture’s role is not obvious. Leave unused loaders empty. H3 still receives every wired image, so `reference_mode` should match the filled loaders.

## Save

Profile **`minimax_h3_image`**. Files go to `{gallery_root}/character_sheets/{datetime}_{seed}.png`.

Embedded metadata includes `prompt`, `seed`, `loras`, `model`, `project`, and `workflow_id` (`gen_minimax_h3_image_manual_character_sheet`).

## Requirements

- ComfyUI with MiniMax H3 Image nodes
- **ComfyUI-ArtsyStages** (Character Sheet Prompt, Base Resolution, LoRAs, Review, Save)
- **KJNodes** for Set/Get
- **ComfyUI-Custom-Scripts** (`ShowText`) for the assembled prompt and saved path previews
