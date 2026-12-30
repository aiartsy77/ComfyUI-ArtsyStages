# music_minimax_music_3.json

**MiniMax Music 3** text-to-music workflow: caption + lyrics → encode → sample → tiled decode → optional master → preview/save.

Rebuild after changing the graph builder:

```bash
python scripts/build_audio_workflows.py
```

## Groups

| Group | Role |
|-------|------|
| Prompt | Caption, lyrics, max duration, seed |
| Model | DiT, text encoder, VAE |
| Generate | MiniMax Music 3 encode, empty latent, KSampler, tiled VAE decode |
| Master | Optional normalize and limit; measure peak/RMS |
| Preview and save | `PreviewAudio` and `SaveAudioAdvanced` |

Cross-group values use KJ `SetNode` / `GetNode`.

## Defaults

| Setting | Value |
|---------|--------|
| DiT | `minimax\minimax_music3_dit_fp16.safetensors` |
| Text encoder | `minimax_music3_text_encoder_pruned_int8_convrot.safetensors` (`CLIPLoader` type `minimax`) |
| VAE | `minimax_music3_dav.safetensors` |
| Duration | 60 seconds (model can end earlier) |
| Sampler | 30 steps, CFG 1.7, `euler` / `simple` |
| Lyrics | `[Instrumental]` |
| Save | `audio/music/minimax_music_3` as FLAC |
| Normalize / Limit | Off |

## Prompting

Write **Caption** in three sections: Global Metadata, Vocal Details, Arrangement. Put structure tags in **Lyrics**: `[Intro]`, `[Verse]`, `[Chorus]`, `[Bridge]`, `[Outro]`. Use `[Instrumental]` when the track should have no vocals.

## Dependencies

- Native ComfyUI MiniMax Music 3 nodes
- KJNodes (`SetNode` / `GetNode`)
- ArtsyStages audio master nodes
