# Krea 2 outfit builder node — functional spec (draft)

Temporary working document. Edit here before implementation. When stable, fold key parts into the non-Illustrious workflow plan and delete or archive this file.

## Purpose

A ComfyUI node (**Build Outfit** or similar) that composes a wearable outfit from dropdowns and colors for Krea 2 and other non-Illustrious workflows. It does **not** load YAML clothing cards, apply LoRAs, or save files.

**Output:** one YAML string with the standard clothing block. A **separate** downstream node will turn that YAML into natural-language prompt text. This node does not emit a ready-made sampler prompt.

## Output contract

Single `STRING` output: YAML document with this shape (only the `clothing` block in v1):

```yaml
clothing:
  upper_body: ""
  lower_body: ""
  extra_front: ""
  extra_rear: ""
  footwear: ""
  headwear: ""
```

### Field semantics

| Field | Role |
| --- | --- |
| `upper_body` | Torso garments: one-piece, jacket, top, set top, outer layer over one-piece |
| `lower_body` | Bottoms, bikini/lingerie bottoms, hosiery |
| `extra_front` | Front-only details implied by garment choice + optional user extra text |
| `extra_rear` | Rear-only details implied by garment choice |
| `footwear` | Shoes/boots/sandals, or empty when barefoot |
| `headwear` | Hats, crowns, hoods, etc., or empty when none |

Empty string means “omit from prompt assembly.” Unused slots stay `""`.

Values are **natural-language clothing phrases** suitable for Krea 2 (short phrases, not Danbooru tags). Fabric is woven into the garment phrase when selected (e.g. `a silk light blue mini dress`), not a separate YAML key in v1.

## Top-level controls

| Control | Values | Notes |
| --- | --- | --- |
| **Gender** | `female` (default), `male` | Filters garment catalogs; does not write gender into YAML (character / base prompt handles subject). |
| **Outfit mode** | `one_piece`, `separates`, `set` | Determines which garment widgets are active. Inactive widgets are ignored. |

## Outfit modes

### `one_piece`

Active:

- One-piece **garment type** (dress, leotard, swimsuit, …)
- **Color** for the one-piece
- Optional **fabric** for the one-piece
- Optional **outerwear** (jacket/coat/cardigan over the one-piece) + its color + optional fabric
- **Hosiery** (+ color / fabric if hosiery implies a distinct material; see hosiery section)
- **Footwear** + footwear color (`match outfit` allowed)
- **Headwear** + optional color (fabric usually N/A for headwear)
- Optional **extra text** → appended to `extra_front`

Mapping:

- One-piece phrase (+ fabric, + color) → `upper_body`
- Outerwear phrase prepended or joined onto `upper_body` when present
- Hosiery → `lower_body` when not `none`
- `footwear`, `headwear` as named

### `separates`

Active:

- **Jacket** (`none` allowed) + color + optional fabric
- **Top** (`none` allowed) + color + optional fabric
- **Bottoms** (`none` allowed) + color + optional fabric
- **Hosiery** (+ color; fabric only if we add fabric-specific hosiery later)
- **Footwear** + color
- **Headwear** + color
- Optional **extra text**

Mapping:

- Jacket + top → `upper_body` (natural join, e.g. “a black blazer over a white blouse”)
- Bottoms + hosiery → `lower_body`

### `set`

**Set type** dropdown replaces free separates lists with coordinated pieces:

| Set | Pieces (each with type, color, optional fabric) |
| --- | --- |
| **Bikini** | style variant, top, bottom, optional cover-up |
| **Lingerie** | bra/bustier/babydoll, bottom/garter piece, optional robe; **teddy** routes user to `one_piece` mode instead |
| **Cheerleader** | crop top, pleated mini skirt, optional jacket |

**Set color:** shared default color; per-piece color may override.

Mapping: same as separates (`upper_body` / `lower_body`).

Mixing a set top with unrelated jeans → user should use **separates** with appropriate top/bottom options.

## Headwear

Always available (all modes). Default: `none`.

When not `none`, phrase → `headwear`.

**Female / unisex catalog (initial):**

| Option | Example emitted phrase |
| --- | --- |
| none | *(empty field)* |
| tiara | a tiara |
| crown | a crown |
| cowboy hat | a cowboy hat |
| baseball cap | a baseball cap |
| stewardess cap | a stewardess cap |
| beret | a beret |
| sun hat | a wide-brim sun hat |
| beanie | a beanie |
| headband | a headband |
| hair ribbon | a hair ribbon |
| maid headband | a frilled maid headband |
| hood (up) | hood up |
| sunglasses (on head) | sunglasses on head |

**Male catalog:** subset where sensible (cap, beanie, cowboy hat, beret, hood, sunglasses on head); omit tiara/stewardess/maid unless we later share unisex lists.

**Color:** optional color widget applies when the headwear option benefits from it (e.g. `a red baseball cap`). `match outfit` optional.

## Fabric (per piece)

Optional **fabric** dropdown per garment slot that supports it. Default: `none` / skip — omit fabric from the phrase.

Apply fabric as an adjective before the garment noun: `a {fabric} {color} {garment}` or `a {color} {fabric} {garment}` (pick one consistent order in implementation; prefer **color then fabric then garment**: `a light blue silk mini dress`).

**Shared fabric list (initial):**

| Value | Phrase fragment |
| --- | --- |
| none | *(omit)* |
| cotton | cotton |
| silk | silk |
| satin | satin |
| lace | lace |
| leather | leather |
| denim | denim |
| wool | wool |
| knit | knit |
| velvet | velvet |
| mesh | mesh |
| latex | latex |
| sheer | sheer |
| sequin | sequined |

**Slots that get a fabric dropdown:**

| Mode | Slots |
| --- | --- |
| one_piece | one-piece garment; outerwear (if not none) |
| separates | jacket, top, bottoms |
| set | each set piece that is a garment (top, bottom, cover-up, etc.) |

Footwear and headwear: **no** fabric dropdown in v1 (material can be implied by type, e.g. leather boots via footwear option later if needed).

Hosiery: no fabric dropdown in v1; type name carries material when relevant (`sheer pantyhose` as hosiery option if desired).

## Hosiery

Shared control in all modes. Default: `none`.

| Option | Maps to `lower_body` (when no separate bottoms, or joined with bottoms) |
| --- | --- |
| none | *(omit)* |
| pantyhose | pantyhose |
| sheer pantyhose | sheer pantyhose |
| thighhighs | thigh-high stockings |
| stockings | stockings |
| knee socks | knee socks |
| ankle socks | ankle socks |
| leggings | leggings |
| **ankle warmers** | **ankle warmers** |

**Color:** optional; `match outfit` allowed.

When both bottoms and hosiery are set, join in `lower_body` (e.g. `a black pencil skirt and sheer pantyhose`).

## Footwear

| Option | Notes |
| --- | --- |
| none / barefoot | empty `footwear` |
| heels, high heels, boots, knee boots, sneakers, sandals, flats, loafers (male), dress shoes (male) | + color; `match outfit` |

## Colors

Per slot where relevant: black, white, red, pink, blue, light blue, navy, green, purple, gold, silver, brown, beige, grey, orange, yellow, plus **match outfit** on secondary pieces (footwear, hosiery, headwear).

Implementation may use bracket markers `[light blue]` in YAML for later color resolution, or bake resolved color into phrases — **decide at implement time**; prefer resolved phrases for Krea unless a shared color resolver is reused.

## Derived `extra_front` / `extra_rear`

Filled from garment metadata tables (not separate user coverage dropdowns):

- crop top → bare midriff (`extra_front`)
- backless one-piece → backless detail (`extra_rear`)
- high-leg leotard → garment on `upper_body`; extras only when they add non-redundant visible detail

User **extra text** appends to `extra_front` (comma or sentence join per assembler convention).

## Gender-specific catalogs

**Female:** full one-piece, separates, sets, heels, hosiery, extended headwear.

**Male:** shirts/tops/trousers/jeans/shorts; one-piece limited (jumpsuit, robe, wetsuit); sets (suit, tuxedo, sports kit) as later expansion; footwear without heels by default; reduced headwear list.

## Prompt language rules

- No Danbooru tags, no LoRA tags, no trigger words in YAML.
- Short phrases; assembler node joins into sentences for `<extra>` or future `<clothing>` placeholder.
- Illustrious clothing cards remain a separate system.

## Out of scope (v1)

- YAML file cards / Illustrious clothing picker
- Clothing LoRAs
- Saving outfit as reusable card
- Pose/perspective-aware hiding of `extra_rear`
- Second output preview string (YAML only)

## Downstream assembler (separate node, not this spec)

- Input: YAML string (clothing block)
- Output: natural-language fragment(s) for prompt parts
- Join `upper_body`, `lower_body`, `footwear`, `headwear`, extras into one or more sentences
- Respect front/rear when a SCENE object exists (future)

## Workflow placement

- Group: **Scene composition** on `image_krea_2_face_upscale.json` (with character / pose nodes when present)
- Wire YAML to assembler → prompt parts / scene detail bus as designed

## Starter garment lists (abbreviated)

**One-piece (female):** dress, mini dress, midi dress, maxi dress, gown, sundress, leotard, high-leg leotard, bodysuit, swimsuit, one-piece swimsuit, bikini-style monokini (or use set), romper, jumpsuit, robe, negligee dress

**Jacket:** none, blazer, suit jacket, jacket, cardigan, coat, denim jacket, leather jacket

**Top:** none, t-shirt, blouse, shirt, crop top, tank top, camisole, sweater, hoodie, tube top, sports bra

**Bottoms:** none, skirt, mini skirt, pleated skirt, pencil skirt, jeans, trousers, dress pants, shorts, bike shorts

**Sets:** bikini, lingerie, cheerleader (piece-level as above)

## Open questions (edit before coding)

- [ ] YAML: resolved color phrases only vs `[color]` markers for a shared resolver
- [ ] Male sets (suit/tux) in v1 or v2
- [ ] Whether `headwear` stays in `clothing` block or moves to top-level `accessories` for parity with character cards
- [ ] Exact join grammar between jacket and top (`over`, `with`, `under`)

## Changelog

| Date | Change |
| --- | --- |
| 2025-12-28 | Initial draft from chat; mode/piece-level/hosiery+ankle warmers/headwear/fabric agreed |