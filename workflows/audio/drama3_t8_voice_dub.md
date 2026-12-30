# drama3_t8_voice_dub.json

**T8 Drama 3** dubbing workflow: encode a **reference** voice card, transcribe (or reuse) the **source** performance, then generate new audio in the reference timbre.

Rebuild after changing the graph builder:

```bash
python scripts/build_audio_drama3_voice_dub_workflow.py
```

## Compared to `drama3_t8_voice_clone.json`

| Workflow | Use when |
|----------|----------|
| `drama3_t8_voice_clone.json` | You type new lines; reference card sets timbre only. |
| `drama3_t8_voice_dub.json` | Another clip defines the script — match its words (ASR or card transcript) in the reference voice. |

Generation follows the **text**, not sample-accurate timing or prosody. Raise **max_frames** on Generate for longer source clips.

## Groups

| Group | Role |
|-------|------|
| Models | `T8DramaLoader` |
| Reference and source | Two **Select Voice Card** nodes, ASR toggle, source preview |
| Transcript | `T8DramaTranscribe`, ASR vs card transcript switch, script preview |
| Generate and save | Reference encode, session, generate, decode, preview, save |

## Inputs

| Node | Purpose |
|------|---------|
| Reference voice card | Timbre — build with `voice_sample.json` |
| Source performance card | Audio to dub; can wire **Load Audio** to **Transcribe** instead |
| Transcribe source with ASR | On: Qwen3-ASR; off: source card **transcript** field |

## Defaults

| Setting | Value |
|---------|--------|
| Main model | `audio\drama3-t8-fp8.safetensors` |
| ASR | `qwen3-asr-06b.safetensors`, language `auto` |
| Generate | `speech`, seed 42, `max_frames` 600 |
| Save | `audio/voice/drama3_dub` as FLAC |

## Dependencies

- [Comfyui-Drama-3](https://github.com/T8mars/Comfyui-Drama-3) with Drama 3 weights
- Qwen3-ASR weights when ASR is enabled (`models/asr/`)
- ArtsyStages **Select Voice Card** and voice cards under `paths.voice_cards`