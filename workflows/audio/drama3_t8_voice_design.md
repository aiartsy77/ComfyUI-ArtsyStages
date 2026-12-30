# drama3_t8_voice_design.json

**T8 Drama 3** workflow to invent a new speaking voice from a **text description** (no reference recording). The graph writes a short sample line, masters it like `voice_sample.json`, and saves a **generated** voice card.

Rebuild after changing the graph builder:

```bash
python scripts/build_audio_drama3_voice_design_workflow.py
```

## Groups

| Group | Role |
|-------|------|
| Prompt | Voice description (`characters`), sample script, character folder, sample file name |
| Model | Drama 3 checkpoint + codec loader |
| Generate | Scene (no references) → decode; KJ `Set`/`Get` for engine and prompts |
| Master | Gain → normalize → compress → limit |
| Preview and save | Save Voice Sample, Save Voice Card (`sample_kind: generated`), previews |

## Prompting

1. **Voice description** — bullet list mapping role names to timbre, age, accent, and delivery. Example format: `- Narrator: Adult woman, warm alto, …`
2. **Sample script** — one line per role using the same names: `Narrator: The quick brown fox…`
3. Leave **references** disconnected on the Scene node.

Drama 3 uses the `characters` block as casting when no reference audio is present. Change **seed** on the Scene node to explore different timbres.

## Defaults

| Setting | Value |
|---------|--------|
| Checkpoint | `audio\drama3-t8-fp8.safetensors` |
| Codec | `drama3-codec.safetensors` |
| `max_frames` | 240 |
| `generation_mode` | `together` |
| Save | `source_samples/<character>/<name>.flac` under `paths.source_root` |
| Card | `cards/voices/<character>/<name>.yaml`, `sample_kind: generated` |

## Dependencies

- [Comfyui-Drama-3](https://github.com/T8mars/Comfyui-Drama-3)
- **KJNodes** — `SetNode` / `GetNode`
- **ArtsyStages** — voice sample save, mastering, voice card YAML

After a card exists, use `drama3_t8_voice_clone.json` with **Select Voice Card** if you want reference-based cloning for longer dialogue.