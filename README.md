# ComfyUI-ArtsyStages

ComfyUI custom nodes and workflows for multi-stage **Illustrious / SDXL character image** generation: YAML **cards** for characters, wardrobe, locations, and scene composition; per-stage settings; optional **review** gates; gallery paths and metadata on save; and an advanced pipeline with polish, **multi-backend upscale**, face/eye detail, and final upscale.

The pack is built to grow into a broader production workspace (video, audio, projects). Today the nodes and main workflows focus on image generation; prompt books for other media live under `prompts/`.

## Features

- **Card libraries** — One YAML file per character, clothing look, location, pose, expression, perspective, style LoRA, substrate, and base prompt template. Pickers in the ComfyUI UI support browse, favorites, inspect, and edit.
- **Scene compose / resolve** — Structured pose + perspective + expression selection, OpenPose paths, visibility and framing metadata for prompt assembly.
- **Prompt pipeline** — Named parts (`<character>`, `<hair>`, `<clothing>`, …), LoRA stack ordering, negatives with optional embeddings, stage-specific overrides.
- **Stages** — Seed, resolution, checkpoint selection, per-stage strength, polish/upscale/face/eye toggles and settings.
- **Upscale backends** — Illustrious SDXL upscale path plus alternate checkpoints (Krea, Flux, MOSS, MiniMax H3 Image, etc.) with separate prompt cards and backend-specific LoRA slots.
- **Save** — Illustrious gallery modes from `save_illustrious` (`collection`, `character`, `catalog`, …) plus a generic chain (`Empty Save Labels` → `Add Save Property` → `Resolve Generic Save Path`) that writes metadata properties onto the PNG and can use Krea 2 modes from `save_krea2` or MiniMax H3 Image modes from `save_minimax_h3_image`.

## Installation

1. Clone or copy this folder into ComfyUI’s `custom_nodes` directory (for example `ComfyUI/custom_nodes/ComfyUI-ArtsyStages`).
2. Install Python dependencies with **ComfyUI’s Python** (not a separate system `pip`). On **Windows portable**, from `ComfyUI\custom_nodes`:

   ```powershell
   ..\..\python_embeded\python.exe -m pip install -r ComfyUI-ArtsyStages\requirements.txt
   ```

   Same layout from the bundle root: `python_embeded\python.exe -m pip install -r ComfyUI\custom_nodes\ComfyUI-ArtsyStages\requirements.txt`

   Other setups: `path\to\your\python.exe -m pip install -r requirements.txt` from this pack folder.

3. Restart ComfyUI so nodes under **ArtsyStages/** appear in the menu.
4. Edit `config.yaml` for your machine: card folder paths, OpenPose image directory, `paths.source_root`, `save_illustrious.gallery_root`, `save_krea2.gallery_root`, and `save_minimax_h3_image.gallery_root`.

Paths in `config.yaml` may be absolute or **pack-relative** (a leading `/` is resolved under this repository, not the filesystem root).

## Configuration

`config.yaml` controls where cards and galleries live. Card libraries default under `data/cards/` (for example `data/cards/illustrious/characters`, `data/cards/generic/poses`, `data/cards/krea2/checkpoints`). Voice sample audio is written under `data/source_audio/` (`paths.source_root`).

Empty schemas for new cards are in `templates/illustrious/` (for example `character_card.yaml`). They are not used as generation data—your libraries under `data/cards/` are.

Picker favorites are JSON under `data/favorites/` (`illustrious/`, `generic/`, plus `krea2/` and `minimax_h3_image/` for those workflows). The whole `data/` tree is gitignored so local libraries and favorites stay on your machine.

If you still have pack-root `cards/` or `sources/` folders from an older layout, path resolution falls back to them until you move content into `data/cards/` and `data/source_audio/`.

## Repository layout

```text
nodes/artsy_stages/     Python nodes and HTTP APIs for card pickers
js/                     ComfyUI frontend extensions (pickers, stage UI)
workflows/              ComfyUI workflow JSON (`image/generate`, `image/edit`, `image/examples`, `audio/`, `video/`)
scripts/                Patch helpers for large workflow graphs (prefer over hand-editing links)
data/
  cards/                YAML card libraries (illustrious, generic, upscale, krea2, minimax_h3_image, voices, …)
  source_audio/         Voice/video source clips for sampling workflows (`source_samples/…`)
  favorites/            Per-picker favorite lists (illustrious, generic, krea2, minimax_h3_image)
templates/illustrious/ Empty card templates for the editor
templates/minimax_h3_image/  MiniMax H3 Image character card template
templates/checkpoints/ Empty checkpoint card template
prompts/                Reusable prompt books (e.g. MiniMax H3 video templates)
docs/                   Design notes (e.g. scene cards plan)
config.yaml             Pack paths and save naming
```

## Workflows

| File | Purpose |
|------|---------|
| **Image generate** (`workflows/image/generate/`) | |
| `gen_illustrious_cards_upscale_face.json` | Shorter Illustrious card pipeline: sampler, upscale, face |
| `gen_krea_2_cards_face_upscale.json` | Krea 2 card txt2img, optional face + pixel upscale ([notes](workflows/image/generate/gen_krea_2_cards_face_upscale.md)) |
| `gen_minimax_h3_image_cards.json` | MiniMax H3 Image cards: character, style LoRA, style prompt, compose scene ([notes](workflows/image/generate/gen_minimax_h3_image_cards.md)) |
| `gen_minimax_h3_image_manual.json` | MiniMax H3 Image manual prompt T2I + optional reference images ([notes](workflows/image/generate/gen_minimax_h3_image_manual.md)) |
| `gen_minimax_h3_image_manual_character_sheet.json` | MiniMax H3 Image six-panel character reference sheet ([notes](workflows/image/generate/gen_minimax_h3_image_manual_character_sheet.md)) |
| `gen_illustrious_cards_polish_upscale_face_eye.json` | Full Illustrious multi-stage pipeline with alternate upscale backends ([notes](workflows/image/generate/gen_illustrious_cards_polish_upscale_face_eye.md)) |
| **Image edit** (`workflows/image/edit/`) | *(empty — add inpaint, resample, and reference-edit graphs here)* |
| **Image examples** (`workflows/image/examples/`) | |
| `basic_example.json` | Cards → prompt parts → sampler → review/save |
| `prompt_and_loras.json` | Prompt and LoRA assembly |
| `review_image.json` | Stage review node |
| **Audio** (`workflows/audio/`) | |
| `voice_sample.json` | ComfyUI Load Audio / Load Video, trim/denoise, **gain → normalize → compress → limit**, save voice clips to `source_samples/<name>` under `paths.source_root`, then **Save Voice Card** YAML under `paths.voice_cards` |
| `drama3_t8_voice_clone.json` | T8 Drama 3 reference clone (`workflow_reference.json` adapted): **Select Voice Card** → `T8DramaReference` (audio + transcript + name), generate, decode, save audio. Requires [Comfyui-Drama-3](https://github.com/T8mars/Comfyui-Drama-3) |
| `seedvc_voice_convert.json` | **Seed-VC** timbre transfer: source performance keeps timing/delivery; target **Voice Card** supplies identity ([notes](workflows/audio/seedvc_voice_convert.md)). Requires [ComfyUI-Timbre-Transfer](https://github.com/ethanfel/ComfyUI-Timbre-Transfer) |
| `drama3_t8_voice_design.json` | T8 Drama 3 **text-description** voice: **Scene** with `characters` + sample script (no reference audio) → master → **Save Voice Sample** / **Save Voice Card** (`generated`). ([notes](workflows/audio/drama3_t8_voice_design.md)) |
| `music_minimax_music_3.json` | MiniMax Music 3 caption + lyrics → sample → optional master → save ([notes](workflows/audio/music_minimax_music_3.md)) |
| `music_cinematic_yue2.json` | YuE2 cinematic score with instrumental LoRA, ABC planning, optional trailer LoRAs ([notes](workflows/audio/music_cinematic_yue2.md)) |
| `sfx_stable_audio_3.json` | Stable Audio 3 Small SFX prompt → sample → preview/save ([notes](workflows/audio/sfx_stable_audio_3.md)) |
| *(node)* **Select Voice Card** | Picker dialog (filter by sample kind) → `AUDIO`, transcript, gender, sample_kind, character, project, card path |
| **Video** (`workflows/video/`) | *(empty — add MiniMax / Ref2VA graphs here)* |

Image workflows are named by intent (`gen` / `edit`) and prompt source (`cards` / `manual`). See [image workflow layout](docs/image-workflow-layout.md).

The main image graph is very large (~30k lines). Before editing it, read **`workflows/image/generate/gen_illustrious_cards_polish_upscale_face_eye.md`** for group layout, KJ `Set`/`Get` bus names, upscale paths, and patch-script playbooks. Prefer running or extending scripts under `scripts/` over manual link surgery in the JSON.

### Typical external nodes

Full pipelines rely on standard ComfyUI nodes plus community packs, for example:

- **KJNodes** — `SetNode` / `GetNode` variable busses  
- **MiniMax Music 3** — song/beat music workflow (`music_minimax_music_3.json`)  
- **YuE2** — cinematic scoring workflow (`music_cinematic_yue2.json`)  
- **Stable Audio 3** — sound-effect workflow (`sfx_stable_audio_3.json`)  
- **ComfyUI-Impact-Pack** (or equivalent) — face detailer, detectors  
- **Ultimate SD Upscale** — tiled upscale stages  
- **MiniMax / Flux / other loaders** — as wired in the upscale backend groups  
- **pysssss** — `ShowText` (optional debugging)

Exact versions depend on how you built your ComfyUI install; open the workflow in ComfyUI once and install anything reported missing.

## Development

- Node mappings: `nodes/artsy_stages/__init__.py`  
- Card APIs: `nodes/artsy_stages/*_api.py` and matching `js/*_picker.js`  
- When adding nodes that affect the pipeline, update the relevant workflow under `workflows/image/generate/`, `workflows/image/edit/`, `workflows/audio/`, or `workflows/video/`  
- Python style: type hints, focused nodes, minimal diff; see `.cursorrules` for project conventions  

## Related docs

- [Scene cards plan](docs/scene-cards-plan.md) — poses, expressions, perspectives as individual YAML cards  
- [Image workflow layout](docs/image-workflow-layout.md) — generate vs edit folders and filename tokens  
- [Non-Illustrious image workflows](docs/non-illustrious-image-workflow-plan.md) — composed generate templates for Krea 2 and similar checkpoints  
- [Prompt book](prompts/README.md) — layout for ComfyUI and LLM prompt templates  
- [Main workflow reference](workflows/image/generate/gen_illustrious_cards_polish_upscale_face_eye.md) — graph structure and upscale invariants  

## License

No license file is included yet. Add one if you publish or share this pack.