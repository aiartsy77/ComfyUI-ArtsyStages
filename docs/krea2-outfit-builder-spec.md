# Krea 2 outfit builder node — functional spec (draft)

Temporary working document. Edit here before implementation. When stable, fold key parts into the non-Illustrious workflow plan and delete or archive this file.

## Purpose

A ComfyUI node (**Build Outfit** or similar) that composes a wearable outfit from dropdowns and colors for Krea 2 and other non-Illustrious workflows. It does **not** load YAML clothing cards, apply LoRAs, or save files.

**Output:** one YAML string that **mirrors the node’s inputs** (stable catalog keys + colors + fabrics). This node does **not** compile phrases, merge slots (`upper_body` / `lower_body`), or derive coverage extras. A **separate** downstream node owns all prompt formatting.

## Output contract

Single `STRING` output: YAML document reflecting **what was selected**, not how it should read in a prompt.

### Principles

1. **Structurally close to the UI** — one YAML object per logical control group (footwear, jacket, set pieces, …).
2. **Catalog keys, not prose** — values are widget option ids (e.g. `light_blue`, `high_leg_leotard`, `match_outfit`), not sentences like “a light blue silk mini dress”.
3. **No Illustrious clothing-card layout** — do not emit `upper_body`, `lower_body`, `extra_front`, `extra_rear` from this node.
4. **Mode-aware shape** — include blocks only for the active `mode`; omit or leave inactive mode branches out of the YAML (prefer **omit** for clarity).
5. **Explicit empties** — use `none` for skipped optional garments (jacket, top, headwear, …). Omitted optional blocks mean “not applicable for this mode”.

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

Footwear and headwear use `type` instead of `garment` (same idea).

Hosiery uses `type` + `color` (no fabric in v1).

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
```

## Top-level controls

| Control | Values | In YAML |
| --- | --- | --- |
| **Gender** | `female` (default), `male` | `gender` — filters UI catalogs only; still emitted for the assembler. |
| **Outfit mode** | `one_piece`, `separates`, `set` | `mode` |
| **Extra text** | multiline string | `extra` |

## Outfit modes (UI only)

Mode determines which widgets are shown. The builder serializes **all widgets in the active mode** to YAML; it does not reinterpret them.

### `one_piece`

Widgets: one-piece garment, color, fabric; outerwear garment, color, fabric; hosiery; footwear; headwear; extra.

### `separates`

Widgets: jacket, top, bottoms (each garment/color/fabric); hosiery; footwear; headwear; extra.

### `set`

Widgets: set kind; shared color; piece-level controls per kind (see set block above); hosiery; footwear; headwear; extra.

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

## Fabric (per piece)

Optional per garment piece block (`fabric: none` when skipped).

**Catalog keys:** `none`, `cotton`, `silk`, `satin`, `lace`, `leather`, `denim`, `wool`, `knit`, `velvet`, `mesh`, `latex`, `sheer`, `sequin`.

**Slots:** one-piece garment, outerwear, jacket, top, bottoms, each set piece garment block. Not on footwear, headwear, or hosiery in v1.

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

`none` = barefoot / omit in assembler.

## Colors

Per-slot color widgets emit **color keys**: `black`, `white`, `red`, `pink`, `blue`, `light_blue`, `navy`, `green`, `purple`, `gold`, `silver`, `brown`, `beige`, `grey`, `orange`, `yellow`, `none`, `match_outfit`.

No phrase compilation here. The assembler resolves `match_outfit` against `shared_color` or a defined precedence (document in assembler spec).

## Gender-specific catalogs

**Female:** full one-piece, separates, sets, heels, hosiery, extended headwear.

**Male:** shirts/tops/trousers/jeans/shorts; limited one-piece; sets (suit, tux, sports kit) later; reduced headwear/footwear lists.

Only changes **which options appear in dropdowns**; YAML shape is unchanged.

## What this node does not do

- Build natural-language prompts or Danbooru tags
- Map to `upper_body` / `lower_body` / `extra_front` / `extra_rear`
- Derive coverage extras (bare midriff, backless, cleavage hints) — assembler uses garment metadata tables
- Join jacket + top, or bottoms + hosiery, into one string
- Apply LoRAs or load clothing file cards

## Downstream assembler (separate node)

- **Input:** YAML string from Build Outfit (shape above)
- **Output:** prompt-ready text (and optionally Illustrious-style `clothing` blocks if something in the pipeline still needs them)
- **Owns:** phrase templates per catalog key, color adjectives, fabric adjectives, join rules (jacket over top, skirt + hosiery), `match_outfit` resolution, derived front/rear extras, SCENE-aware rear hiding (future)

## Out of scope (v1)

- YAML file cards / Illustrious clothing picker
- Clothing LoRAs
- Saving outfit as reusable card
- Second output preview string (YAML only)

## Workflow placement

- Group: **Scene composition** on `image_krea_2_face_upscale.json` (with character / pose nodes when present)
- Build Outfit → assembler → prompt parts / scene detail bus

## Starter garment lists (abbreviated)

Use stable **keys** in implementation (column shows human label).

**One-piece (female):** `dress`, `mini_dress`, `midi_dress`, `maxi_dress`, `gown`, `sundress`, `leotard`, `high_leg_leotard`, `bodysuit`, `swimsuit`, `one_piece_swimsuit`, `romper`, `jumpsuit`, `robe`, `negligee_dress`, …

**Jacket:** `none`, `blazer`, `suit_jacket`, `jacket`, `cardigan`, `coat`, `denim_jacket`, `leather_jacket`

**Top:** `none`, `t_shirt`, `blouse`, `shirt`, `crop_top`, `tank_top`, `camisole`, `sweater`, `hoodie`, `tube_top`, `sports_bra`

**Bottoms:** `none`, `skirt`, `mini_skirt`, `pleated_skirt`, `pencil_skirt`, `jeans`, `trousers`, `dress_pants`, `shorts`, `bike_shorts`

**Sets:** `bikini`, `lingerie`, `cheerleader` (piece-level as in set block)

## Open questions (edit before coding)

- [ ] Omit inactive mode blocks vs emit empty stubs (recommend **omit**)
- [ ] Male sets (suit/tux) in v1 or v2
- [ ] Single global `schema_version: 1` key for forward-compatible assembler
- [ ] Whether assembler outputs one sentence or structured `PROMPT_PARTS.clothing`

## Changelog

| Date | Change |
| --- | --- |
| 2025-12-28 | Initial draft from chat; mode/piece-level/hosiery+ankle warmers/headwear/fabric agreed |
| 2025-12-29 | Output is input-shaped YAML (catalog keys); no upper_body/lower_body compilation in builder |