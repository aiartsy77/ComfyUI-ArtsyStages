# MiniMax H3 prompt templates

H3 always generates video and stereo audio together. Write prompts in English. Spoken lines go in `<d>` tags. On-screen text goes in English double quotes.

## Modes and folders

| Folder | Mode | Checkpoint | What you wire |
| --- | --- | --- | --- |
| `t2va/` | Text to audio-video | FL2VA | Prompt only |
| `i2va/` | First frame to audio-video | FL2VA | `first_frame` |
| `fl2va/` | First and last frame | FL2VA | `first_frame` and `last_frame` |
| `l2va/` | Last frame to audio-video | FL2VA | `last_frame` |
| `ref2va/` | Full reference | Ref2VA | Images, videos, audio |

T2VA, I2VA, FL2VA, and L2VA share the FL2VA weights and the Image to Video node. Which sockets you fill selects the mode. Ref2VA needs the Ref2VA weights and the Reference to Video node.

## How to use a template

1. Open the file for the mode, situation, and gender.
2. Read the `#` notes for wiring, duration, and placeholder meanings.
3. Copy from `PASTE FROM HERE` to the end of the file.
4. Replace every `{{placeholder}}` token.
5. Paste the result into the H3 prompt field.

Leave no `{{...}}` token in the final prompt. Placeholder names are lowercase snake_case, so a fill function can match `\{\{([a-z][a-z0-9_]*)\}\}`.

## Shared rules

- `[Shot 1]` has no timestamp. Later shots use `[Shot N] At MM:SS.mmm`.
- Camera moves are written as actions: type, then optional `with small amplitude` / `with large amplitude` and `at slow speed` / `at fast speed`.
- Speakers use stable IDs `(S1)`, `(S2)`. Dialogue stays inside `<d>[Language] ...</d>`.
- Every template already sets `non_diegetic_music: N/A`. Leave that line unless a later shot needs score.
- Voice templates already set `overall_soundscape` to spoken dialogue only, with no ambience or action noise. Change that line only when a shot needs room tone or effects.
- Templates without voice still have a `{{soundscape}}` slot.
- H3 local sampling uses `cfg` 1. Write what should appear. Ban lists add unwanted ideas.
- Clip length snaps to the `17k+5` frame grid at 24 fps. A 5 second request is 124 frames, about 5.17 seconds. Put that real duration in FL2VA and L2VA alignment lines.

## Voice audio in this book

When a template mentions voice audio, `<Audio 1>` holds the exact spoken lines for one character. Transcribe those lines into the `<d>` slot. The templates mark that audio `partially_copy` so the spoken performance is reused, and the default soundscape keeps the clip to those spoken lines only. Switch the marker to `fully_copy` only when the voice file should become the entire final soundtrack.

## Ref2VA reference order

On `MiniMaxH3ReferenceToVideo`:

- `ref_image_0` is `<Picture 1>`, then Picture 2, and so on
- `ref_video_0` is `<Video 1>`
- Video soundtracks become `<Audio N>` first, in video order
- Standalone `ref_audio` clips follow those soundtracks

If a continuation clip should not donate its old soundtrack, leave `ref_video_audio` empty so the new voice file stays `<Audio 1>`.

## Shared placeholder names

These names are reused across templates when the meaning is the same:

- `appearance`, `style`, `lighting`, `camera`, `location`
- `start_pose`, `end_pose`, `shot`
- `language`, `dialogue`, `voice`, `speech_action`, `speech_delivery`
- `opening_action`, `closing_action`, `soundscape`, `duration`

Each file header lists the exact set for that template.

## Files

Each mode folder has `template_male.txt` and `template_female.txt`.

`ref2va/` also has situation prompts:

| File stem | References |
| --- | --- |
| `start_frame_voice_*` | Starting frame + voice audio |
| `same_start_end_frame_*` | One picture as both start and end frame |
| `same_start_end_frame_voice_*` | One picture as both start and end frame + voice audio |
| `start_end_frame_voice_*` | Start frame + end frame + voice audio |
| `character_sheet_location_*` | Character sheet + location picture |
| `character_sheet_location_voice_*` | Character sheet + location picture + voice audio |
| `extend_video_voice_*` | Source video to extend + voice audio |
