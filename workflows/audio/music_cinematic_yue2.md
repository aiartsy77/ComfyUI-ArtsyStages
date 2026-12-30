# music_cinematic_yue2.json

**YuE2** cinematic scoring workflow: style + structure tags → ABC plan → music tokens → sample → decode → optional master → preview/save.

Rebuild after changing the graph builder:

```bash
python scripts/build_audio_workflows.py
```

Use **MiniMax Music 3** (`music_minimax_music_3.json`) when you want a song with beat, hook, or vocals. This graph is for moody or melodic underscore.

## Groups

| Group | Role |
|-------|------|
| Prompt | Style, lyrics/structure tags, max duration, seed, ABC planning toggle |
| Model | YuE2 checkpoint, instrumental LoRA, optional Two Steps From Hell LoRAs |
| Generate | ABC plan, music-token generation, KSampler, VAE decode |
| Master | Optional normalize and limit; measure peak/RMS |
| Preview and save | `PreviewAudio` and `SaveAudioAdvanced` |

Cross-group values use KJ `SetNode` / `GetNode`.

## Defaults

| Setting | Value |
|---------|--------|
| Checkpoint | `audio\yue2_3b_int8_convrot.safetensors` |
| Instrumental LoRA | `yue2\ar_lora_inst_v3abc_comfyui.safetensors` at CLIP 1.0, MODEL 0 |
| TSFH AR / NAR | Loaded, strengths 0. Raise AR CLIP to about 0.5 and NAR MODEL to about 0.375 for epic trailer color |
| ABC planning | On, mode `full` |
| Duration | 60 seconds (generation can stop earlier) |
| Sampler | 32 steps, CFG 1.0, `dpm_2` / `sgm_uniform` |
| Lyrics | `[instrumental]` plus `[intro]` `[build]` `[climax]` `[outro]` |
| Save | `audio/music/cinematic_yue2` as FLAC |
| Normalize / Limit | Off |

## Prompting

Put production notes in **Style**: mood, tempo, key, orchestra or electronic color, and whether drums are absent. Keep **Lyrics** as section tags with no sung words.

Example electronic variant:

`Instrumental cinematic electronic score, slow 70 BPM, analog synth pads, pulsing bass, sparse piano, no drums, no vocals`

Turn ABC planning off only if you want YuE2 to skip the symbolic score. Empty ABC forces generate mode off.

## Dependencies

- Native ComfyUI YuE2 nodes
- KJNodes (`SetNode` / `GetNode`)
- ArtsyStages audio master nodes
