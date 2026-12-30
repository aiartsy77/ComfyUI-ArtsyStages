# Scene cards plan: poses, expressions, perspectives

This is the working design. Implementation starts with card loading, the picker/editor UI, compose/resolve nodes, and catalog migration. Conditional details remain a later phase.

The goal is to replace the old PeerNodes monolith YAML + dropdown combo with **one YAML card per selectable item**, managed from the ComfyUI UI the same way character cards already are, and to give later prompt assembly enough structured facts for conditional details such as cleavage or thigh gap.

## What exists today

### ArtsyStages
- Character cards are individual YAML files under a configurable folder.
- `Load Character Card` has a picker: filter, favorites, subfolders, inspect/edit/create via raw YAML.
- `character_card.yaml` already splits body and clothing by view (`front` / `rear`, `extra_front` / `extra_rear`).

### Old PeerNodes combo flow
- Three catalog files: `perspectives.yaml`, `expressions.yaml`, `poses.yaml`.
- Each catalog had `entries` and `groups`.
- `PeerPresetCombiner` dropdowns listed both entry keys and group keys, then emitted a semicolon combo. The old combiner wrote `perspective;expression;pose`. This pack uses the order from the original request: **pose;perspective;expression**, for example `SITTING_CROSSED;FRONT_ABOVE;RANDOM_SMILE`, with an optional fourth extra-prompt part.
- `PeerComboResolver` loaded the three catalogs, picked a random group member from a seed, and returned prompt strings plus a coarse `visibility_key` such as `FRONT_4`.
- Pose entries could be a prompt, a LoRA prompt, or an OpenPose image + prompt.
- `override_perspective: true` dropped the perspective prompt. Visibility still came from the *selected* perspective key, even when the pose LoRA implied a different view.
- Front/rear/side was guessed from words in the perspective key (`REAR`, `BEHIND`, `SIDE`). That is too brittle for conditional clothing details.

The old catalogs are large: about 500 pose keys, of which about 450 point at OpenPose images. Individual cards plus folders scale better than one 2700-line file, and match the character-card workflow.

## Design principles

1. **One card = one selectable unit.** An expression, a perspective, a pose, or a group of those.
2. **Cards carry facts, not just prompt text.** Visibility, framing, pose tags, clothing support, and override flags are explicit fields.
3. **Structured selection is the node interface.** Compose outputs a `SCENE_SELECTION` object. The semicolon combo string remains a compact metadata/export format, not the main wire between nodes. Resolution happens later, with a seed.
4. **Pickers beat giant dropdowns.** Reuse the character-card list UI, with type-specific forms instead of raw YAML as the default editor.
5. **Conditionals evaluate a resolved scene.** Pose and perspective publish facts; character and wardrobe declare what they can show; a later resolve node decides which extra prompt fragments apply.
6. **Keep nodes focused.** Load, compose, resolve, and apply conditionals stay separate.

## Card types and folders

Configurable paths in `config.yaml`:

```yaml
paths:
  character_cards: /cards/illustrious/characters
  perspective_cards: /cards/illustrious/perspectives
  expression_cards: /cards/illustrious/expressions
  pose_cards: /cards/illustrious/poses
  substrate_cards: /cards/illustrious/substrates
  style_cards: /cards/illustrious/styles
  openpose: ""   # absolute or pack-relative folder of OpenPose images
```

Suggested layout:

```
cards/
  perspectives/
    FRONT_ABOVE.yaml
    groups/RANDOM_REAR.yaml
  expressions/
    SMILE_CLOSED.yaml
    groups/RANDOM_SMILE.yaml
  poses/
    SITTING_CROSSED.yaml
    lora/LORA_CAMMY_STRETCH.yaml
    openpose/kicks/OPENPOSE_KICK_1.yaml
    groups/RANDOM_SITTING.yaml
```

Card identity is the `id` field. File names should match the id when possible. Subfolders are for humans; pickers search id, name, path, tags, and prompt text.

Shared fields on every scene card:

| Field | Purpose |
| --- | --- |
| `id` | Stable key used in combos and group membership |
| `name` | Display name in the picker |
| `kind` | Type-specific: see below |
| `tags` | Free labels for filtering and conditions |
| `notes` | Optional author notes, never sent to the prompt |

Empty templates live under `templates/illustrious/`, like `character_card.yaml`:

- `perspective_card.yaml`
- `expression_card.yaml`
- `pose_card.yaml`

## Perspective cards

A perspective is how the camera sees the subject. It must say what is actually visible, not rely on the id containing `REAR`.

`kind` is `view` or `group`.

```yaml
id: "FRONT_ABOVE"
name: "Front, from above"
kind: "view"
prompt: "from above, fisheye lens, close, intimate"
zoom: 3
facing: "front"          # front | rear | side | three_quarter
visible:
  front: true
  rear: false
framing:
  face: true
  torso: true
  hips: true
  thighs: false
  legs: false
  full_body: false
tags:
  - close
  - from_above
notes: ""
```

Recommended meaning:

- `visible.front` / `visible.rear`: whether that side of the body and clothing can appear. A three-quarter view can set both true. A tight portrait can set both false if the torso is out of frame.
- `framing.*`: which regions are in shot. Thigh gap needs `framing.thighs`.
- `zoom`: keep the old 1–5 scale for compatibility with later crop/upscale logic.
- `facing`: useful as a tag and for UI grouping; visibility booleans are the source of truth.

Group card:

```yaml
id: "RANDOM_REAR"
name: "Random rear view"
kind: "group"
members:
  - REAR_NORMAL
  - REAR_FULL
  - REAR_BELOW
  - REAR_WORM_EYE
tags:
  - rear
notes: ""
```

Group members are ids of **non-group** cards of the same type. Nested groups are rejected at save and resolve time so random choice stays predictable.

## Expression cards

Expressions stay simple. `kind` is `prompt` or `group`.

```yaml
id: "SMILE_CLOSED"
name: "Closed-mouth smile"
kind: "prompt"
prompt: "smile, closed mouth"
tags:
  - smile
notes: ""
```

```yaml
id: "RANDOM_SMILE"
name: "Random smile"
kind: "group"
members:
  - SMILE_CLOSED
  - SMILE_PARTED
  - SMILE_BIG
tags:
  - smile
notes: ""
```

The old catalog stored prompt expressions as bare strings. Migration wraps those as `kind: prompt`.

## Pose cards

A pose is one of four kinds: `prompt`, `lora`, `openpose`, or `group`.

### Prompt pose

```yaml
id: "LEANING_FORWARD"
name: "Leaning forward"
kind: "prompt"
prompt: "leaning forward, arched back"
override_perspective: false
lora: ""
trigger: ""
openpose: ""
zoom: 0                 # 0 means "use the perspective zoom"
visible:                # used only when this pose overrides perspective
  front: false
  rear: false
framing:
  face: false
  torso: false
  hips: false
  thighs: false
  legs: false
  full_body: false
tags:
  - leaning_forward
  - standing
notes: ""
```

### LoRA pose

LoRA poses often bake in a camera view. Split the LoRA tag out of the prompt, matching character cards.

```yaml
id: "LORA_CAMMY_STRETCH"
name: "Cammy stretch"
kind: "lora"
prompt: "stretching, standing, leaning forward, arms up, interlocked fingers, full body"
lora: "<lora:Cammy_Stretch_Pose:1>"
trigger: "cammystretch"
override_perspective: true
openpose: ""
zoom: 5
visible:
  front: true
  rear: false
framing:
  face: true
  torso: true
  hips: true
  thighs: true
  legs: true
  full_body: true
tags:
  - stretching
  - leaning_forward
notes: ""
```

### OpenPose pose

```yaml
id: "OPENPOSE_KICK_1"
name: "Kick 1"
kind: "openpose"
prompt: "high leg, bent knee, dynamic action pose, fighting stance"
lora: ""
trigger: ""
openpose: "zz_selection/kick_1.jpg"
override_perspective: true
zoom: 5
visible:
  front: true
  rear: false
framing:
  face: true
  torso: true
  hips: true
  thighs: true
  legs: true
  full_body: true
tags:
  - action
  - kick
notes: ""
```

`openpose` is relative to `paths.openpose`. The resolve node outputs an absolute image path for ControlNet / OpenPose loaders.

### Perspective override

When `override_perspective` is true:

- The selected perspective card is **not** added to the prompt.
- Visibility, framing, and zoom come from the **pose card**, because that pose owns the camera.
- The selection still records the originally selected perspective id, so the choice is reproducible and visible in metadata.
- The composer UI should show a notice: this pose overrides perspective.

When override is false, visibility and framing come from the perspective card. Pose zoom of `0` means inherit perspective zoom; a positive pose zoom wins, matching old LoRA/OpenPose entries that set zoom themselves.

This fixes the old bug where a rear-view pose LoRA could still be treated as a front view because the unused perspective key said `FRONT`.

### Pose tags for later conditions

Tags are the pose vocabulary for conditionals. A starter set, not a closed enum:

- Stance: `standing`, `sitting`, `kneeling`, `lying`, `all_fours`
- Torso: `leaning_forward`, `bent_over`, `arched_back`
- Legs: `thighs_together`, `thighs_apart`, `legs_crossed`, `legs_in_view`

Authors can add more. The condition editor should autocomplete tags already used on cards.

Group pose cards use the same `kind: group` + `members` shape as expressions and perspectives. A group may mix prompt, LoRA, and OpenPose members.

## Selection, combo strings, and nodes

Nodes pass a structured selection. The combo string is derived from that selection for the UI, image metadata, copy-paste, and replay.

Combo format, used only as export/metadata/import:

```
POSE;PERSPECTIVE;EXPRESSION
POSE;PERSPECTIVE;EXPRESSION;extra prompt
```

Example: `SITTING_CROSSED;FRONT_ABOVE;RANDOM_SMILE`

Ids are the tokens, not file paths. That keeps metadata short and independent of folder moves, as long as ids stay unique within a card type. Extra prompt text should avoid semicolons; if a semicolon is present, everything after the third separator is treated as extra.

Suggested `SCENE_SELECTION` shape:

```yaml
pose: "SITTING_CROSSED"
perspective: "FRONT_ABOVE"
expression: "RANDOM_SMILE"
extra: ""
combo: "SITTING_CROSSED;FRONT_ABOVE;RANDOM_SMILE"
```

The selection stores **requested** ids, including groups. Resolve expands groups with a seed and records both requested and resolved ids.

### Proposed nodes

| Node | Role |
| --- | --- |
| Load Perspective Card | Load one card by path, output `PERSPECTIVE_CARD` |
| Load Expression Card | Load one card by path, output `EXPRESSION_CARD` |
| Load Pose Card | Load one card by path, output `POSE_CARD` |
| Compose Scene | UI: pick pose, perspective, expression; output `SCENE_SELECTION` and combo string |
| Resolve Scene | Resolve a selection or imported combo with a seed; output `SCENE` plus useful pins |
| Apply Conditional Details | Later: character + wardrobe + scene → extra prompt fragments |

`Load * Card` nodes reuse the character picker pattern: searchable list, favorites, subfolders, new/edit. They exist so a card can be inspected or wired manually.

`Compose Scene` is the everyday node. It does **not** need three separate load nodes. It has three card pickers, an optional extra-prompt field, and a live preview of the combo string. Selecting a group is allowed; random choice happens at resolve time.

`Resolve Scene` inputs:

- `SCENE_SELECTION` from Compose Scene
- optional combo string, used when no selection is connected, so a saved metadata combo can be replayed
- seed

If both a selection and a combo string are present, the structured selection wins.

Outputs:

- `SCENE` dictionary
- pose / perspective / expression prompt strings
- combined scene prompt
- pose LoRA string
- OpenPose image path
- combo string for metadata
- resolved ids after group picks

Suggested `SCENE` shape:

```yaml
combo: "LEANING_FORWARD;FRONT_ABOVE;RANDOM_SMILE"
seed: 123
pose_id: "LEANING_FORWARD"
perspective_id: "FRONT_ABOVE"
expression_id: "SMILE_PARTED"      # after group resolve
requested_expression_id: "RANDOM_SMILE"
override_perspective: false
prompts:
  pose: "leaning forward, arched back"
  perspective: "from above, fisheye lens, close, intimate"
  expression: "smile, parted lips"
  extra: ""
lora: ""
openpose_path: ""
zoom: 3
visible:
  front: true
  rear: false
framing:
  face: true
  torso: true
  hips: true
  thighs: false
  legs: false
  full_body: false
tags:
  - leaning_forward
  - standing
  - close
  - from_above
  - smile
```

A later character-prompt node consumes `CHARACTER_CARD` + optional wardrobe + `SCENE`. This plan stops at producing a correct `SCENE` and the card fields those later nodes need. Conditional evaluation is specified now so the card schema does not have to change later.

## Conditional prompt details

Some fragments should appear only for certain combinations. Two examples:

1. **Massive cleavage** when clothing supports cleavage, the pose leans the torso toward camera, and the front is visible.
2. **Thigh gap** when the character has that trait, thighs are in view, the view is front or rear, and clothing does not hide the thighs.

The old `FRONT_4` / `REAR_5` key cannot express this. Cleavage is not “any front view”; thigh gap is not “full body”.

### Who owns which facts

| Source | Declares |
| --- | --- |
| Perspective card | What the camera can see |
| Pose card | Body arrangement tags; camera facts if it overrides perspective |
| Character card | Body traits and character-specific extras |
| Wardrobe card | What clothing supports or obscures |

Do not put combo logic inside pose YAML such as “if this pose and that outfit, add cleavage”. That would duplicate the same rule across hundreds of poses.

### Character and wardrobe fields to add later

These are schema additions for the prompt-assembly phase, not for the first scene-card implementation. They are listed so the condition language has a home.

Character card:

```yaml
body:
  description: ""
  front: "large breasts"
  rear: ""
  traits:
    - thigh_gap
details:
  - prompt: "thigh gap"
    when:
      character_traits: [thigh_gap]
      visible_any: [front, rear]
      framing: [thighs]
      clothing_obscures_none: [thighs]
```

Wardrobe / clothing:

```yaml
supports:
  - cleavage
obscures:
  - thighs          # e.g. a long dress
details:
  - prompt: "massive cleavage"
    when:
      clothing_supports: [cleavage]
      visible: [front]
      pose_tags_any: [leaning_forward, bent_over]
```

If wardrobe cards are not in use yet, the same `supports`, `obscures`, and `details` blocks can live on the character card’s clothing section.

### Condition vocabulary

Keep the language small and form-editable:

- `visible: [front]` / `visible_any: [front, rear]`
- `framing: [thighs]` — all listed regions must be in view
- `pose_tags_any` / `pose_tags_all` / `pose_tags_none`
- `character_traits`
- `clothing_supports`
- `clothing_obscures_none`
- `perspective_ids` / `pose_ids` as escape hatches for one-off cases

All clauses in `when` are AND. Use `*_any` when OR is needed. Empty `when` means always apply.

`Apply Conditional Details` would:

1. Build a fact bag from `SCENE`, character, and clothing.
2. Evaluate character details, then clothing details.
3. Return the matching prompt fragments, plus a debug list of which rules fired and which failed.

Authors should be able to preview this from the UI: pick a character, pose, and perspective, and see which details would apply. That preview is the difference between a usable system and a pile of silent YAML rules.

### Why details live on character/clothing cards

The extra prompt is about the character or outfit, not about the pose. “Massive cleavage” belongs with the body/clothing that can show it. Pose and perspective only answer “is this visible right now?”

Shared rules such as a global `massive_cleavage` card are possible later if the same detail is copied across many outfits. Start with details on the cards that own the prompt text.

## UI

Character cards currently use a YAML textarea. Scene cards have kinds, booleans, member lists, and file paths, so a **form editor with a YAML tab** is the better default.

### Shared picker behavior
Same as character cards:

- Nodes show only the selected card. Click it to open a picker dialog.
- Filter, favorites, refresh
- Subfolders
- New / edit / delete selected, with a confirmation prompt before the file is removed
- Empty state with path-configuration help
- Inspect, create, edit, and delete cards from the dialog

Picker rows should show more than a name:

- Expression: prompt preview, or `group · 7 members`
- Perspective: `front` / `rear` badges, zoom, framing summary
- Pose: kind badge (`prompt` / `lora` / `openpose` / `group`), override badge, OpenPose thumbnail when the image exists

### Form editor
The form changes with `kind`.

- Expression prompt: id, name, prompt, tags
- Expression group: id, name, searchable member checklist
- Perspective view: prompt, facing, visible front/rear, framing checkboxes, zoom
- Pose: kind switch reveals LoRA/trigger or OpenPose path; override checkbox reveals visible/framing/zoom
- YAML tab: same save path as today, for paste and bulk edits

Save validates:

- unique id within that card type
- group members exist and are not groups
- OpenPose path is present for `kind: openpose`
- LoRA kind has a LoRA string
- override poses fill in visibility, otherwise conditions will misfire

### Compose Scene UI
Show three compact selected-card slots for pose, perspective, and expression. Click a slot to open that type's picker dialog. Show the resulting combo string as a preview. The resolved facts preview is optional here because groups are not rolled until resolve.

If the selected pose overrides perspective, dim the perspective picker and explain why it will be ignored for prompting, while still storing the selection.

### Card management outside a workflow
A dedicated **Manage Scene Cards** node is optional. The load/compose nodes already open the editor. If card libraries get large, a manage-only node is a convenience, not a requirement.

## Migration from old catalogs

Add `migrate_scene_cards.py`, in the same spirit as `migrate_character_cards.py`.

Mapping:

- Each old entry becomes one card; filename = id.
- Bare-string expressions become `kind: prompt`.
- Perspective dicts keep `prompt` and `zoom`. Infer `visible` / `facing` from the old key-name heuristic **once**, then let the user correct cards in the UI. Mark inferred cards with a tag such as `needs_review`.
- Pose dicts:
  - `openpose_path` → `kind: openpose`
  - prompt containing `<lora:` → `kind: lora`, with the tag extracted into `lora`
  - otherwise `kind: prompt`
- Old groups become group cards under `groups/`.
- OpenPose paths stay relative to the configured OpenPose folder.

Migration should not invent pose tags beyond obvious id tokens (`SITTING` → `sitting`). Conditional quality depends on authors tagging poses and setting framing; a review pass is expected.

## Implementation order

Build in this order so each step is usable:

1. **Config, templates, load/save/list** for the three card types, including uniqueness and group validation.
2. **Picker + form editor UI** for perspective, expression, and pose cards.
3. **Compose Scene** and **Resolve Scene**, including structured selection, combo export/import, seeded group picks, perspective override, LoRA split, and OpenPose path resolve.
4. **Migrate old catalogs**, then correct inferred perspective visibility on important views.
5. **Character/wardrobe `supports` / `obscures` / `traits` / `details`**, plus **Apply Conditional Details** and a preview.
6. Wire `SCENE` into the later character prompt / stage pipeline.
7. **Build Prompt Parts**, **Fill Stage Prompts**, and **Apply LoRA Stack**, plus `workflows/image/examples/prompt_and_loras.json`.

Example workflow in `/workflows` should be added when compose/resolve nodes land.

Out of scope for the first implementation pass: full character prompt assembly, wardrobe card UI, stage graphs, and metadata embedding. Those should consume `SCENE` rather than re-parse combo YAML.

## Confirmed decisions

1. **One file per card**, including groups, instead of keeping the old monolith catalogs.
2. **Combo order is `pose;perspective;expression`**, matching the original request. The old PeerNodes combiner used a different order.
3. **Form editor first, YAML tab second** for scene cards.
4. **Conditionals live as `details` on character and clothing cards**, evaluated against scene facts.
5. **Phase 1–4 first** (cards, UI, compose/resolve, migration). Conditional details follow once character prompt resolving is in reach.
6. **Nodes pass `SCENE_SELECTION` / `SCENE`.** The semicolon combo string is kept for metadata, preview, and replay.
7. **Base prompt cards** use `<part>` placeholders such as `<character>` and `<expression>`. Face detailer cards use `kind: face` and a different template from full-image cards.
8. **LoRAs travel as a `LORA_STACK`**, not as tags inside the CLIP prompt. `Build Prompt Parts` collects character, pose, clothing, location, substrate, and style LoRAs, and writes text-only parts. `Apply LoRA Stack` loads that stack; the face stage keeps character and style LoRAs and skips pose, clothing, and location unless opted in.
9. **CLIP prompts stay tag-free.** Fill nodes strip leftover `<lora:...>` tags. Clothing trigger words go into `<clothing>`; `<clothing_lora_tag>` remains a known placeholder for older templates.
