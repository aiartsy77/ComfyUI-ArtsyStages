# Prompt book

Reusable prompt material for ArtsyStages and related generation work.

## Layout

```
prompts/
  llm/                         System prompts for LLM helpers
  comfyui/
    minimax_h3/                MiniMax H3 video prompt templates
    minimax_h3_image/          MiniMax H3 Image notes, including character sheets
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
- Prompt bodies use `{{placeholder}}` tokens such as `{{appearance}}` and `{{dialogue}}`. A later fill function can replace each token by name.
- Each template header lists the placeholders used in that file and what value belongs in each one.
- MiniMax H3 templates already set `non_diegetic_music: N/A`. Voice templates also default `overall_soundscape` to spoken lines only.
- Male and female variants differ in speaker description, pronouns, and default voice identity. Keep the gender of the on-screen character and the voice sample aligned.

## Current focus

MiniMax H3 video templates live in `comfyui/minimax_h3/`. MiniMax H3 Image notes live in `comfyui/minimax_h3_image/`. LLM helper prompts live in `llm/`. Cursor project skills for MiniMax H3 Image prompting live in `.cursor/skills/`.
