# Ref2VA prompts

Use the Ref2VA checkpoint and the Reference to Video node. Limits: up to 9 images, 3 videos, and 3 audio clips.

## Labels

- `<Subject N>` reusable person, place, outfit, or other visible content
- `<Picture N>` a still used as first frame, last frame, sheet, or composition anchor
- `<Video N>` a whole-video source for edit or continuation
- `<Audio N>` a copied or referenced sound

Give a character-sheet image its own `<Picture N>`, describe the panels, and point the shot at a panel so the model does not spawn extra people.

## Audio markers used here

- `partially_copy` — exact spoken lines from the voice file are reused; the default soundscape adds no ambience
- `fully_copy` — the file becomes the complete final audio track

Voice templates already fill `overall_soundscape` with spoken dialogue only, and every Ref2VA file already ends with `non_diegetic_music: N/A`.

## Situation wiring

Connect references in this order so the labels in each file stay valid.

### `start_frame_voice_*`
- Picture 1: starting frame
- Audio 1: voice with exact lines

### `same_start_end_frame_*`
- Picture 1: the still, used as the first frame
- Picture 2: the same still, used as the last frame

### `same_start_end_frame_voice_*`
- Picture 1: the still, first frame
- Picture 2: the same still, last frame
- Audio 1: voice with exact lines

### `start_end_frame_voice_*`
- Picture 1: start frame
- Picture 2: end frame
- Audio 1: voice with exact lines

### `character_sheet_location_*`
- Picture 1: character sheet
- Picture 2: location picture

### `character_sheet_location_voice_*`
- Picture 1: character sheet
- Picture 2: location picture
- Audio 1: voice with exact lines

### `extend_video_voice_*`
- Video 1: the clip to extend, 24 fps
- Audio 1: voice with exact lines for the continued action
- Leave the source soundtrack unwired unless you also want that old audio as a separate `<Audio N>`
