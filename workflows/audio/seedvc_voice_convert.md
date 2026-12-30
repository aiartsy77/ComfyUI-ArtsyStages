# seedvc_voice_convert.json

**Seed-VC** zero-shot voice conversion: the **source** clip keeps words, pacing, and delivery; only **timbre** comes from the target voice card.

Rebuild after changing the graph builder:

```bash
python scripts/build_audio_seedvc_voice_convert_workflow.py
```

## Compared to `drama3_t8_voice_clone.json`

| Workflow | Mechanism |
|----------|-----------|
| `drama3_t8_voice_clone.json` | Generative TTS from **new text** with a reference timbre |
| `seedvc_voice_convert.json` | **Voice conversion** — re-skins an existing performance |

## Groups

| Group | Role |
|-------|------|
| Model | `SeedVCModelLoader` (44.1 kHz, auto-download) |
| Source and target | Load source performance, **Select Voice Card** target, previews, seed |
| Seed-VC convert | `SeedVCVoiceConversion` |
| Stereo and save | `SeedVCRestoreOriginalStereo`, optional limit, preview, FLAC save |

## Defaults

| Setting | Value |
|---------|--------|
| `diffusion_steps` | 30 |
| `cfg_rate` | 0.7 |
| `reference_seconds` | 20 |
| `length_adjust` | 1.0 (preserve timing) |
| `auto_f0_adjust` | Off (preserve source pitch) |
| Save | `audio/voice/seedvc_convert` as FLAC |

## Dependencies

Install [ComfyUI-Timbre-Transfer](https://github.com/ethanfel/ComfyUI-Timbre-Transfer) under `ComfyUI/custom_nodes`, then install its requirements with **the same Python that runs ComfyUI** (not a system `pip`).

**Windows portable** — run from `ComfyUI\custom_nodes` (embedded Python is two levels up: `ComfyUI_windows_portable\python_embeded`):

```powershell
# cwd: ComfyUI_windows_portable\ComfyUI\custom_nodes
git clone https://github.com/ethanfel/ComfyUI-Timbre-Transfer.git
..\..\python_embeded\python.exe -m pip install -r ComfyUI-Timbre-Transfer\requirements.txt
```

**Other installs** (venv or source tree): `path\to\that\python.exe -m pip install -r ComfyUI-Timbre-Transfer/requirements.txt`

Restart ComfyUI after installing.

On first queue, ~2.5 GB of Seed-VC weights download to `ComfyUI/models/seed_vc`.

Artsystages **Select Voice Card** expects YAML voice cards from `voice_sample.json`.