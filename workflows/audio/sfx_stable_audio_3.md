# sfx_stable_audio_3.json

**Stable Audio 3 Small SFX** text-to-audio workflow: prompt + duration → encode → sample → decode → preview/save.

Rebuild after changing the graph builder:

```bash
python scripts/build_audio_workflows.py
```

## Groups

| Group | Role |
|-------|------|
| Prompt | SFX description, duration, seed |
| Model | Small SFX checkpoint and T5Gemma text encoder |
| Generate | CLIP encode, empty latent, KSampler, VAE decode |
| Master | Measure levels; optional peak limit |
| Preview and save | `PreviewAudio` and `SaveAudioAdvanced` |

Cross-group values use KJ `SetNode` / `GetNode`.

## Defaults

| Setting | Value |
|---------|--------|
| Checkpoint | `audio\stable_audio_3_small_sfx.safetensors` |
| Text encoder | `t5gemma_b_b_ul2.safetensors` (`CLIPLoader` type `stable_audio`) |
| Duration | 7 seconds (Small SFX max 120 seconds) |
| Sampler | 8 steps, CFG 1.0, `lcm` / `simple` |
| Save | `audio/sfx/stable_audio_3` as FLAC |
| Limit | Off |

## Prompting

Describe the source, material, space, and how the sound changes over time. Keep the duration close to the event: short hits around 1–3 seconds, actions around 3–8 seconds, ambience longer.

## Dependencies

- Native ComfyUI Stable Audio 3 support
- KJNodes (`SetNode` / `GetNode`)
- ArtsyStages audio master nodes
