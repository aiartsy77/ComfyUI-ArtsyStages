# Krea 2 outfit builder node — functional spec (draft)

Temporary working document. Edit here before implementation. When stable, fold key parts into the non-Illustrious workflow plan and delete or archive this file.

## Purpose

A ComfyUI node (**Build Outfit** or similar) that composes a wearable outfit from dropdowns and colors for Krea 2 and other non-Illustrious workflows. It does **not** load YAML clothing cards, apply LoRAs, or save files.

**Output:** one YAML string that **mirrors the node’s inputs** (stable catalog keys + colors + fabrics). This node does **not** compile phrases, merge slots (`upper_body` / `lower_body`), or derive coverage extras. Turning YAML into sampler prompt text is **out of scope** for this spec (a future assembler node or manual wiring).

## Output contract

Single `STRING` output: YAML document reflecting **what was selected**, not how it should read in a prompt.

### Principles

1. **Structurally close to the UI** — one YAML object per logical control group (footwear, jacket, set pieces, …).
2. **Catalog keys, not prose** — values are widget option ids (e.g. `light_blue`, `high_leg_leotard`, `match_outfit`), not sentences like “a light blue silk mini dress”.
3. **No Illustrious clothing-card layout** — do not emit `upper_body`, `lower_body`, `extra_front`, `extra_rear` from this node.
4. **Mode-aware shape** — YAML includes only blocks for the active `mode` (see [UI visibility and YAML](#ui-visibility-and-yaml)).
5. **Explicit empties** — use `none` for skipped optional garments within the active mode (jacket, top, headwear, …). Keys for **other modes** are not emitted at all.

### Top-level shape

```yaml
gender: female
mode: separates
extra: ""
footwear:
  type: heels
  color: black
headwear:
  type: none
  color: none
hosiery:
  type: ankle_warmers
  color: match_outfit
jewelry:
  earrings:
    type: none
    color: none
  necklace:
    type: none
    color: none
  wrist:
    type: none
    color: none
# mode-specific blocks below (one of one_piece | separates | set)
```

`gender` and `mode` are always present. `extra` is optional user free text (empty string when unused).

### Piece block shape

Any garment slot that supports type + color + fabric uses the same object:

```yaml
garment: pencil_skirt   # catalog key; none when skipped
color: black            # color key; none when N/A
fabric: none            # fabric key; none = not selected
```

Footwear, headwear, and jewelry slots use `type` instead of `garment` (same idea).

Hosiery uses `type` + `color` (no fabric in v1).

Jewelry uses a fixed parent object with three child slots (see [Jewelry](#jewelry-proposed-for-v1)).

### `mode: one_piece`

```yaml
one_piece:
  garment: high_leg_leotard
  color: light_blue
  fabric: none
outerwear:
  garment: none
  color: none
  fabric: none
```

`outerwear` is always emitted in this mode (jacket/coat/cardigan over the one-piece).

### `mode: separates`

```yaml
jacket:
  garment: blazer
  color: black
  fabric: wool
top:
  garment: blouse
  color: white
  fabric: silk
bottoms:
  garment: pencil_skirt
  color: black
  fabric: none
```

### `mode: set`

```yaml
set:
  kind: bikini
  shared_color: gold
  bikini:
    style: triangle
    top:
      garment: bikini_top
      color: gold
      fabric: none
    bottom:
      garment: bikini_bottom
      color: gold
      fabric: none
    cover_up:
      garment: none
      color: none
      fabric: none
```

`kind` selects which nested block is populated (`bikini`, `lingerie`, `cheerleader`). Only the block matching `kind` is required; other set blocks are omitted.

**Lingerie** nested keys (v1): `bra` (or bustier/babydoll via `garment`), `bottom`, `robe` — each a piece block. **Teddy** is not a set; use `one_piece` with an appropriate garment key.

**Cheerleader:** `top`, `skirt`, `jacket` (optional piece blocks).

**Set color:** `shared_color` is the default; per-piece `color` may override when the widget differs from shared (emit actual widget value, not resolved inherit).

### Example full output (`separates`)

```yaml
gender: female
mode: separates
extra: ""
footwear:
  type: heels
  color: black
headwear:
  type: baseball_cap
  color: red
hosiery:
  type: sheer_pantyhose
  color: match_outfit
jacket:
  garment: none
  color: none
  fabric: none
top:
  garment: crop_top
  color: white
  fabric: cotton
bottoms:
  garment: mini_skirt
  color: pink
  fabric: none
jewelry:
  earrings:
    type: hoop_earrings
    color: gold
  necklace:
    type: pendant_necklace
    color: silver
  wrist:
    type: wristband
    color: match_outfit
```

## Top-level controls

| Control | Values | In YAML |
| --- | --- | --- |
| **Gender** | `female` (default), `male` | `gender` — filters UI catalogs; still emitted in YAML. |
| **Outfit mode** | `one_piece`, `separates`, `set` | `mode` |
| **Extra text** | multiline string | `extra` |

## UI visibility and YAML

**Agreed behavior:** inactive mode inputs are **hidden in the ComfyUI node** (not merely disabled). The user only sees widgets for the current `mode`, plus shared widgets (footwear, headwear, hosiery, jewelry, extra).

When serializing:

- Emit YAML only for **visible** controls (active mode + shared).
- **Do not** emit `one_piece`, `jacket`/`top`/`bottoms`, or `set` blocks for modes that are not selected.
- Within the active mode, optional garments set to skip still appear in YAML as `garment: none` (and matching `color` / `fabric` `none` where applicable).

Changing `mode` or `gender` hides garment widgets; **widget values are retained** when hidden so switching back restores the previous selection. Hidden mode data is **not** written to the output YAML.

### Frontend (ComfyUI JS)

**Agreed:** show/hide is done in a **frontend extension**, not by changing backend `INPUT_TYPES` per execution.

- Register a node extension for Build Outfit (same pattern as `js/character_traits.js`, `js/review_image.js`).
- Expose **all** garment widgets from Python `INPUT_TYPES` in a fixed order; the extension toggles visibility from `mode` and `gender`.
- Use shared helpers from `js/picker_ui.js` (`hideWidget`, and the inverse show/restore pattern used elsewhere) so hidden widgets take no layout space.
- On `mode` / `gender` / `set.kind` widget change: recompute visible widget set, hide the rest, optionally `fitCompactNode` after visibility changes.
- **Do not** clear hidden widget values when hiding (retain for UX).
- When `gender` is `male`, hide `set` mode from the `mode` widget if it is a combo (or force `mode` away from `set` when switching to male — pick one behavior in implementation; prefer hiding `set` from the combo and coercing invalid stored `set` to `separates` on gender change).

Backend `build_outfit` (or equivalent) receives the full widget bag every run but **serializes only the active mode** (+ shared fields), ignoring hidden-mode values for YAML output.

## Outfit modes

Mode determines which garment widgets are shown. The builder serializes **visible widgets only**; it does not reinterpret them.

### `one_piece`

Widgets: one-piece garment, color, fabric; outerwear garment, color, fabric; hosiery; footwear; headwear; jewelry; extra.

### `separates`

Widgets: jacket, top, bottoms (each garment/color/fabric); hosiery; footwear; headwear; jewelry; extra.

### `set`

Widgets: set kind; shared color; piece-level controls per kind (see set block above); hosiery; footwear; headwear; jewelry; extra.

Mixing a bikini top with jeans is a **separates** workflow, not set.

## Headwear

Always serialized (all modes).

```yaml
headwear:
  type: tiara
  color: none
```

**Catalog keys (female / unisex, initial):** `none`, `tiara`, `crown`, `cowboy_hat`, `baseball_cap`, `stewardess_cap`, `beret`, `sun_hat`, `beanie`, `headband`, `hair_ribbon`, `maid_headband`, `hood_up`, `sunglasses_on_head`.

**Male:** subset (`none`, `baseball_cap`, `beanie`, `cowboy_hat`, `beret`, `hood_up`, `sunglasses_on_head`, …).

`color`: color key or `none` / `match_outfit` when the UI offers it.

**Overlap with jewelry:** `tiara` and `crown` stay on **headwear** only. Ear/neck/wrist adornment uses **jewelry** slots below.

## Jewelry (proposed for v1)

Treat jewelry like headwear: **shared across all modes**, always visible, always serialized under one parent key. No fabric dropdown. Each slot is `type` + `color` (metal / stone tone via color keys, same list as garments).

```yaml
jewelry:
  earrings:
    type: hoop_earrings
    color: gold
  necklace:
    type: choker
    color: black
  wrist:
    type: bracelet
    color: silver
```

Default for each slot: `type: none`, `color: none`.

### UI layout suggestion

Group widgets under a visual **Jewelry** section in the node (order after headwear, before `extra`):

| Slot | Widget prefix (example) | Role |
| --- | --- | --- |
| Earrings | `earrings_type`, `earrings_color` | Ear adornment |
| Necklace | `necklace_type`, `necklace_color` | Neck line |
| Wrist | `wrist_type`, `wrist_color` | Bracelets, bangles, wristbands (not gloves) |

Optional v1.1: collapse to three type dropdowns only and default `color` to `match_outfit` when type ≠ `none` — **v1 recommendation:** expose color on every slot for control.

### Catalog keys — earrings

`none`, `stud_earrings`, `hoop_earrings`, `small_hoops`, `drop_earrings`, `dangle_earrings`, `pearl_earrings`, `chandelier_earrings`, `ear_cuff`

### Catalog keys — necklace

`none`, `choker`, `pendant_necklace`, `chain_necklace`, `pearl_necklace`, `layered_necklace`, `statement_necklace`, `lariat_necklace`

### Catalog keys — wrist

`none`, `bracelet`, `bangle`, `wristband`, `cuff_bracelet`, `beaded_bracelet`, `tennis_bracelet`, `leather_wristband`

(`watch` deferred — reads as prop/timepiece; use `extra` or a later accessories pass if needed.)

### Gender

- **Female:** full catalogs above.
- **Male:** allow `none` on all slots; useful wrist/neck options such as `chain_necklace`, `leather_wristband`, `bracelet`; keep earring catalog minimal (`none`, `stud_earrings` only) or hide earring widgets in JS when `gender` is `male` (retain values, omit `earrings` from YAML only if hidden entirely — **prefer emit `earrings: { type: none }` always** for a stable shape).

### Serializer

Always emit the full `jewelry` object with three children when jewelry is in scope for v1. Assembler decides whether `type: none` slots appear in prompt text.

## Fabric (per piece)

Optional per garment piece block (`fabric: none` when skipped).

**Catalog keys:** `none`, `cotton`, `silk`, `satin`, `lace`, `leather`, `denim`, `wool`, `knit`, `velvet`, `mesh`, `latex`, `sheer`, `sequin`.

**Slots:** one-piece garment, outerwear, jacket, top, bottoms, each set piece garment block. Not on footwear, headwear, hosiery, or jewelry in v1.

## Hosiery

```yaml
hosiery:
  type: ankle_warmers
  color: match_outfit
```

**Catalog keys:** `none`, `pantyhose`, `sheer_pantyhose`, `thighhighs`, `stockings`, `knee_socks`, `ankle_socks`, `leggings`, `ankle_warmers`.

## Footwear

```yaml
footwear:
  type: heels
  color: black
```

**Catalog keys:** `none`, `heels`, `high_heels`, `boots`, `knee_boots`, `sneakers`, `sandals`, `flats`, `loafers`, `dress_shoes`, … (gender-filtered).

`none` = barefoot / no footwear called out in later prompt use.

## Colors

Per-slot color widgets emit **color keys**: `black`, `white`, `red`, `pink`, `blue`, `light_blue`, `navy`, `green`, `purple`, `gold`, `silver`, `brown`, `beige`, `grey`, `orange`, `yellow`, `none`, `match_outfit`.

No phrase compilation here. `match_outfit` is stored as the literal key; resolution happens outside this node (not specified here).

## Gender-specific catalogs

**Female:** all three modes (`one_piece`, `separates`, `set`); full garment catalogs; heels; hosiery; extended headwear.

**Male:** `one_piece` and `separates` only — **no `set` mode** in v1 (no suit/tux/sports-kit sets). Garment lists: shirts/tops/trousers/jeans/shorts; limited one-piece; reduced headwear/footwear lists.

Gender changes **which mode options and dropdown entries exist**; the YAML shape for a given mode is unchanged.

## What this node does not do

- Build natural-language prompts or Danbooru tags
- Map to `upper_body` / `lower_body` / `extra_front` / `extra_rear`
- Derive coverage extras (bare midriff, backless, cleavage hints)
- Join jacket + top, or bottoms + hosiery, into one string
- Apply LoRAs or load clothing file cards
- Prompt / assembler nodes (YAML → natural language, `PROMPT_PARTS`, scene bus)

## Out of scope (v1)

- **Assembler** — any node that turns this YAML into prompt text or Illustrious-style `clothing` blocks
- **Male sets** — suit, tuxedo, sports kit, or other male `set` mode
- **Schema versioning** — no `schema_version` (or similar) in output YAML yet
- YAML file cards / Illustrious clothing picker
- Clothing LoRAs
- Saving outfit as reusable card
- Second output preview string (YAML only)

## Workflow placement

- Group: **Scene composition** on `image_krea_2_face_upscale.json` (with character / pose nodes when present)
- Wire Build Outfit YAML output as needed when an assembler exists; until then, output is standalone for inspection or custom nodes

## Starter garment lists (abbreviated)

Use stable **keys** in implementation (column shows human label).

**One-piece (female):** `dress`, `mini_dress`, `midi_dress`, `maxi_dress`, `gown`, `sundress`, `leotard`, `high_leg_leotard`, `bodysuit`, `swimsuit`, `one_piece_swimsuit`, `romper`, `jumpsuit`, `robe`, `negligee_dress`, …

**Jacket:** `none`, `blazer`, `suit_jacket`, `jacket`, `cardigan`, `coat`, `denim_jacket`, `leather_jacket`

**Top:** `none`, `t_shirt`, `blouse`, `shirt`, `crop_top`, `tank_top`, `camisole`, `sweater`, `hoodie`, `tube_top`, `sports_bra`

**Bottoms:** `none`, `skirt`, `mini_skirt`, `pleated_skirt`, `pencil_skirt`, `jeans`, `trousers`, `dress_pants`, `shorts`, `bike_shorts`

**Sets:** `bikini`, `lingerie`, `cheerleader` (piece-level as in set block)

## Decisions (locked for v1)

| Topic | Decision |
| --- | --- |
| Inactive mode blocks | **Omit from YAML.** Inactive mode widgets are **hidden** in the node (not shown, not serialized). |
| Male sets | **Not in v1.** Male has no `set` mode. |
| Schema versioning | **None** for now. |
| Assembler | **Out of scope** for this spec; implement Build Outfit only. |
| Show/hide widgets | **ComfyUI JS extension** (`hideWidget` / show helpers in `js/picker_ui.js`); backend keeps a stable full widget list. |
| Hidden widget values | **Retain** when mode/gender hides controls; YAML still omits inactive mode blocks. |
| Jewelry | **Proposed for v1:** `jewelry.earrings`, `jewelry.necklace`, `jewelry.wrist` (`type` + `color` each); shared widgets like headwear. |

## Open questions (edit before coding)

- [ ] Confirm jewelry in v1 scope (spec recommends **yes**)
- [ ] Male earrings: minimal combo vs hide earrings widgets in JS (spec recommends **minimal combo**, stable YAML shape)

## Changelog

| Date | Change |
| --- | --- |
| 2025-12-28 | Initial draft from chat; mode/piece-level/hosiery+ankle warmers/headwear/fabric agreed |
| 2025-12-29 | Output is input-shaped YAML (catalog keys); no upper_body/lower_body compilation in builder |
| 2025-12-29 | Locked: hidden inactive mode UI + omit YAML blocks; no male sets, no schema version, assembler out of scope |
| 2025-12-29 | Locked: JS visibility toggle; retain hidden widget values across mode/gender changes |
| 2025-12-29 | Proposed jewelry block: earrings, necklace, wrist (`type` + `color`) |