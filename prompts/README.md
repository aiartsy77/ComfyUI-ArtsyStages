# Prompt book

Reusable prompt material for ArtsyStages and related generation work.

## Layout

```
prompts/
  llm/                         System prompts for LLM helpers (fill in later)
  comfyui/
    minimax_h3/                MiniMax H3 video prompt templates
      t2va/                    Text to audio-video
      i2va/                    First frame to audio-video
      fl2va/                   First and last frame to audio-video
      l2va/                    Last frame to audio-video
      ref2va/                  Full-reference audio-video
```

## Conventions

- Prompt files are plain text meant to be pasted into the model prompt box.
- Lines that start with `#` are usage notes. Leave them out of the paste.
- Copy from the line `PASTE FROM HERE` down to the end of the file.
- Replace every `{{CUSTOM: ...}}` marker before generating. Those markers are the only spots that need a new description for each shot.
- MiniMax H3 templates already set `non_diegetic_music: N/A`. Voice templates also default `overall_soundscape` to spoken lines only.
- Male and female variants differ in speaker description, pronouns, and default voice identity. Keep the gender of the on-screen character and the voice sample aligned.

## Current focus

MiniMax H3 templates live in `comfyui/minimax_h3/`. LLM helper prompts will go in `llm/` when those tasks are defined.
