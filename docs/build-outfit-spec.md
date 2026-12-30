# Build Outfit node — spec v1

**Status:** Ready for implementation (Build Outfit + JS only; assembler and workflow wiring later).

**Reuse:** Shared pack node for **non-Illustrious** workflows (Krea 2, MOSS, Flux, and similar). Output is workflow-neutral YAML (catalog keys). Illustrious pipelines keep clothing **file cards** and `Select Clothing` instead.

Compose an outfit from dropdowns → one **YAML string** mirroring widget state (not prose). No clothing cards, LoRAs, or prompt compilation in this node.

**First workflow:** `gen_krea_2_cards_face_upscale.json` — Scene composition group (other workflows wire the same `yaml` output when needed).

## Out of scope (v1)

Assembler (YAML → text), Illustrious `upper_body` slots, save/load cards, schema version, male `set` mode, second preview output.

## Implementation

| Item | Value |
| --- | --- |
| Class | `ArtsyStages_BuildOutfit` |
| Display name | `Build Outfit` |
| Category | `ArtsyStages/Scene` |
| Python | `nodes/artsy_stages/generic/outfit.py` (+ catalog helpers in same module or `shared/`) |
| Register | `nodes/artsy_stages/generic/__init__.py` → pack `NODE_*_MAPPINGS` |
| Frontend | `js/build_outfit.js` (extension; `hideWidget` from `js/picker_ui.js`) |
| Output | `RETURN_TYPES = ("STRING",)`, `RETURN_NAMES = ("yaml",)` |

**Widget names:** snake_case aligned to YAML (e.g. `gender`, `mode`, `one_piece_garment`, `set_kind`, `set_shared_color`, `set_school_style`, `set_school_top_garment`, `footwear_type`, `earrings_type`). Serializer maps widgets → nested dict → `yaml.dump`.

**UI order:** gender/mode, then main clothing (one piece, top+bottoms, or set pieces), then jacket/outerwear, hosiery, footwear, headwear, earrings, necklace, wrist. Hide color/fabric when the garment or accessory type is `none`.

## Output rules

1. Emit **active `mode`** blocks + always: `gender`, `mode`, `footwear`, `headwear`, `hosiery`, `jewelry`.
2. **Omit** inactive mode data (`one_piece` vs `jacket`/`top`/`bottoms` vs `set`).
3. Optional garments in active mode: `garment: none` (+ `color`/`fabric` `none`).
4. Hidden set sub-pieces: **omit** key (e.g. no `blazer` when `school_uniform.style` is `serafuku`).
5. Values are **catalog keys** (`light_blue`, `match_outfit`), never sentences.

**Piece block:** `garment`, `color`, `fabric` (accessories use `type` + `color`).

```yaml
# separates (illustrative)
gender: female
mode: separates
footwear: { type: heels, color: black }
headwear: { type: none, color: none }
hosiery: { type: knee_socks, color: white }
jewelry:
  earrings: { type: none, color: none }
  necklace: { type: none, color: none }
  wrist: { type: none, color: none }
jacket: { garment: none, color: none, fabric: none }
top: { garment: blouse, color: white, fabric: silk }
bottoms: { garment: pleated_skirt, color: navy, fabric: none }
```

```yaml
# set → school_uniform serafuku (illustrative)
set:
  kind: school_uniform
  shared_color: navy
  school_uniform:
    style: serafuku
    top: { garment: sailor_collar_top, color: white, fabric: none }
    bottoms: { garment: pleated_skirt, color: navy, fabric: none }
    neckwear: { garment: neckerchief, color: red, fabric: none }
```

`one_piece` adds `one_piece` + `outerwear` piece blocks. `set` adds `set` with `kind`, `shared_color`, and one nested object named for `kind`.

## UI visibility (JS)

- Inactive **mode** widgets: **hidden** (not disabled); values **retained**.
- Also hide by `set.kind`, `school_uniform.style`, `service_uniform.style`, `idol.layout`.
- Hide color/fabric (and accessory color) when the garment or type is `none`.
- **Male:** remove `set` from `mode` combo; if stored mode was `set`, coerce to `separates`.
- Backend receives all widgets; serializes only visible/active paths.
- Section icons and horizontal rules separate garment groups. Color widgets show a swatch.

## Controls

| Control | YAML |
| --- | --- |
| Gender | `female` (default) \| `male` — filters dropdowns, always emitted |
| Mode | `one_piece` \| `separates` \| `set` (female only) |

Shared on every mode: jacket/outerwear, hosiery, footwear, headwear, jewelry (3× type+color).

## Set kinds — piece fields

Only emit the nested object for current `set.kind`. Per-piece colors are widget values (may differ from `shared_color`; store as-is, do not resolve `match_outfit` in this node).

| `set.kind` | Nested key | Fields |
| --- | --- | --- |
| `bikini` | `bikini` | `style`; `top`, `bottom`, `cover_up` |
| `lingerie` | `lingerie` | `bra`, `bottom`, `robe` |
| `cheerleader` | `cheerleader` | `top`, `skirt`, `jacket` |
| `school_uniform` | `school_uniform` | `style`: `serafuku` \| `blazer`; `top`, `bottoms`, `neckwear`; `blazer` only if `style: blazer` |
| `service_uniform` | `service_uniform` | `style`: `military` \| `police` \| `stewardess`; see below |
| `idol` | `idol` | `layout`: `dress` \| `top_skirt`; see below |
| `magical_girl` | `magical_girl` | `dress` |

**`service_uniform` visibility**

| style | Pieces |
| --- | --- |
| `military`, `police` | `jacket`, `top`, `bottoms` |
| `stewardess` | `top`, `bottoms` (no jacket) |

Caps: **headwear** (`military_cap`, `police_cap`, `stewardess_cap`), not under `set`.

**`idol` visibility**

| layout | Pieces |
| --- | --- |
| `dress` | `dress`, optional `jacket` |
| `top_skirt` | `top`, `skirt`, optional `jacket` |

Teddy → `one_piece`, not lingerie set.

## Catalog keys (v1)

**Colors (all color widgets):** `black`, `white`, `red`, `pink`, `blue`, `light_blue`, `navy`, `green`, `purple`, `electric_purple`, `magenta`, `teal`, `cyan`, `gold`, `silver`, `brown`, `beige`, `grey`, `orange`, `yellow`, `none`, `match_outfit`

**Fabric (garment pieces only):** `none`, `cotton`, `silk`, `satin`, `lace`, `leather`, `denim`, `wool`, `knit`, `velvet`, `mesh`, `latex`, `sheer`, `sequin`

**Hosiery:** `none`, `pantyhose`, `sheer_pantyhose`, `thighhighs`, `stockings`, `knee_socks`, `ankle_socks`, `leggings`, `ankle_warmers`

**Footwear:** `none`, `heels`, `high_heels`, `platform_heels`, `boots`, `knee_boots`, `sneakers`, `sandals`, `flats`, `loafers`, `dress_shoes` (gender-filter heels on male)

**Headwear:** `none`, `tiara`, `crown`, `cowboy_hat`, `baseball_cap`, `stewardess_cap`, `police_cap`, `military_cap`, `sailor_hat`, `beret`, `sun_hat`, `beanie`, `headband`, `hair_ribbon`, `maid_headband`, `hood_up`, `sunglasses_on_head` (male: no tiara/maid by default)

**Jewelry** (female + male, same lists): earrings — `stud_earrings`, `hoop_earrings`, `small_hoops`, `drop_earrings`, `dangle_earrings`, `pearl_earrings`, `chandelier_earrings`, `ear_cuff`; necklace — `choker`, `pendant_necklace`, `chain_necklace`, `pearl_necklace`, `layered_necklace`, `statement_necklace`, `lariat_necklace`; wrist — `bracelet`, `bangle`, `wristband`, `cuff_bracelet`, `beaded_bracelet`, `tennis_bracelet`, `leather_wristband`

**Female — one_piece garment:** `dress`, `mini_dress`, `midi_dress`, `maxi_dress`, `gown`, `princess_dress`, `ball_gown`, `frilled_dress`, `idol_dress`, `magical_girl_dress`, `summer_dress` (saved `sundress` → `summer_dress`; assembler adds **short dress** and **sundress** to prompts), `leotard`, `high_leg_leotard`, `bodysuit`, `swimsuit`, `one_piece_swimsuit`, `romper`, `jumpsuit`, `robe`, `negligee_dress`, …

**Female — separates / set pieces:** jackets — `blazer`, `suit_jacket`, `jacket`, `military_jacket`, `police_jacket`, `cardigan`, `coat`, `denim_jacket`, `leather_jacket`; tops — `t_shirt`, `blouse`, `shirt`, `uniform_blouse`, `sailor_collar_top`, `crop_top`, `tank_top`, `camisole`, `sweater`, `hoodie`, `tube_top`, `sports_bra`; bottoms — `skirt`, `mini_skirt`, `pleated_skirt`, `pencil_skirt`, `jeans`, `trousers`, `dress_pants`, `shorts`, `bike_shorts`; neckwear — `neckerchief`, `ribbon`, `tie`; bikini/lingerie/cheerleader/idol garment keys as needed (`bikini_top`, `bra`, `idol_dress`, …)

**Male — one_piece:** `shirt`, `robe`, `jumpsuit`, `wetsuit` (no gown/idol/magical girl keys in dropdown)

**Male — separates:** tops — `t_shirt`, `shirt`, `hoodie`, `sweater`; jackets — `jacket`, `blazer`, `coat`; bottoms — `jeans`, `trousers`, `shorts`, `dress_pants`; use headwear for military/police (no `service_uniform` set)

## Look → path (assembler later)

| Look | Path |
| --- | --- |
| Princess / ball | `one_piece` → `princess_dress` / `ball_gown` + `tiara` |
| Idol | `set.idol` or `one_piece` → `idol_dress` |
| Magical girl | `set.magical_girl` or `one_piece` → `magical_girl_dress` |
| Serafuku | `set.school_uniform` + `style: serafuku` |
| JK / blazer uniform | `set.school_uniform` + `style: blazer` or separates |
| Military / police | `set.service_uniform` + matching headwear |

Fine detail (insignia, sleeves) is out of this node.

## Locked decisions

| Topic | Decision |
| --- | --- |
| Pack placement | **Generic** (`generic/outfit.py`), not `krea2/` — reusable across workflows |
| YAML shape | Input-shaped keys; no `upper_body` compilation |
| Hidden modes | Omit from YAML; JS hides widgets |
| Hidden values | Retained when switching mode/gender/set |
| Male `set` | No set mode; coerce to `separates` |
| Jewelry | Full slots for female and male |
| Assembler / version | Out of scope |

## Changelog

- **2025-12-29:** v1 condensed; costume/uniform set kinds locked.
- **2025-12-29:** Generic reusable node (`ArtsyStages/Scene`); doc renamed to `build-outfit-spec.md`.
- **2026-12-29:** Removed `extra`; reordered UI; hide details when garment is `none`; added colors and `platform_heels`.
- **2026-12-29:** One-piece `summer_dress` entry; legacy `sundress` key maps to it; prompts include short dress and sundress wording.