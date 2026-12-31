"""Generate MiniMax H3 Image YAML cards from the local LoRA library."""

from __future__ import annotations

from pathlib import Path

PACK_ROOT = Path(__file__).resolve().parents[1]
CARDS = PACK_ROOT / "cards" / "minimax_h3_image"
LORA_ROOT = Path(r"D:/ai/ComfyUI_windows_portable/ComfyUI/models/loras")

HOODGRADE2_LORA = "minimax_h3_image/style/hoodgrade2_h3image_ep14.safetensors"
HOODGRADE2_VARIANTS = (
    "ultraviolet",
    "cobalt",
    "dayfornight",
    "steelblue",
    "tealbath",
    "dashglow",
    "slateroom",
    "whitehouse",
    "pinkroom",
    "emberhome",
    "amber",
    "crimson",
    "redroom",
    "redcar",
    "lampwood",
    "library",
    "ivorymansion",
    "coldwoods",
    "dustroad",
    "goldenstreet",
    "overcast",
    "yellowjacket",
    "yellowkitchen",
    "starnight",
    "wetneon",
    "greennight",
    "barberhaze",
    "dinerwood",
    "nightmansion",
)


def lora_tag(relative: str, weight: float = 1.0) -> str:
    stem = relative.replace("\\", "/").removesuffix(".safetensors")
    return f"<lora:{stem}:{weight:g}>"


def preview_for(relative: str) -> str:
    path = LORA_ROOT / relative
    for suffix in (".webp", ".jpg", ".jpeg", ".png"):
        candidate = path.with_suffix(suffix)
        if candidate.is_file():
            return str(candidate).replace("\\", "/")
    return ""


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text if text.endswith("\n") else f"{text}\n", encoding="utf-8")


def character_yaml(
    *,
    id_: str,
    name: str,
    lora_path: str,
    trigger: str,
    eyes: str,
    hair: str,
    skin: str,
    body: str,
    upper: str = "",
    lower: str = "",
    footwear: str = "",
    accessories: str = "",
    extra: str = "",
    notes: str = "",
) -> str:
    return f"""id: "{id_}"
name: "{name}"
lora: "{lora_tag(lora_path)}"
trigger: "{trigger}"
prefix: ""

traits:
  eyes: "{eyes}"
  hair: "{hair}"
  skin: "{skin}"

body:
  description: "{body}"
  front: ""
  rear: ""

clothing:
  upper_body: "{upper}"
  lower_body: "{lower}"
  footwear: "{footwear}"
  extra_front: ""
  extra_rear: ""
  lora: ""

accessories: "{accessories}"

extra: "{extra}"
extra_negative: ""

locations:
  default_lora: ""
  list:
    - ""

tags:
  - minimax_h3_image
  - character
notes: "{notes}"
"""


def style_yaml(
    *,
    id_: str,
    name: str,
    lora_path: str,
    trigger: str,
    tags: list[str],
    weight: float = 1.0,
    notes: str = "",
) -> str:
    tag_lines = "\n".join(f'  - "{tag}"' for tag in tags) or "  []"
    preview = preview_for(lora_path)
    lora_stem = Path(lora_path).stem
    return f"""id: "{id_}"
name: "{name}"
lora: "{lora_stem}"
creator: ""
path: "{lora_path.replace(chr(92), "/")}"
trigger: "{trigger}"
preview: "{preview}"
weight: {weight:g}
tags:
{tag_lines}
notes: "{notes}"
"""


def prompt_yaml(*, id_: str, name: str, prompt: str, tags: list[str], notes: str = "") -> str:
    tag_lines = "\n".join(f"  - {tag}" for tag in tags)
    escaped = prompt.replace('"', '\\"')
    if "\n" in prompt:
        body = "prompt: |\n" + "\n".join(f"  {line}" if line else "" for line in prompt.splitlines())
    else:
        body = f'prompt: "{escaped}"'
    return f"""id: "{id_}"
name: "{name}"
kind: "prompt"
{body}
tags:
{tag_lines}
notes: "{notes}"
"""


def base_yaml(*, id_: str, name: str, prompt: str, tags: list[str], notes: str = "") -> str:
    tag_lines = "\n".join(f"  - {tag}" for tag in tags)
    body = "prompt: |\n" + "\n".join(f"  {line}" if line else "" for line in prompt.splitlines())
    return f"""id: "{id_}"
name: "{name}"
kind: "image"
{body}
tags:
{tag_lines}
notes: "{notes}"
"""


def checkpoint_yaml(
    *,
    id_: str,
    name: str,
    checkpoint: str,
    tags: list[str],
    notes: str,
) -> str:
    tag_lines = "\n".join(f"  - {tag}" for tag in tags)
    return f"""id: "{id_}"
name: "{name}"
family: "minimax_h3_image"
loader: "minimax_h3"
checkpoint: "{checkpoint}"
text_encoder: "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors"
vae: "minimax_h3_image_vae_fp16.safetensors"
sampler: "euler"
scheduler: "simple"
cfg: 1.0
steps: 6
tags:
{tag_lines}
notes: "{notes}"
"""


def main() -> None:
    characters = [
        (
            "elaine.yaml",
            character_yaml(
                id_="elaine",
                name="Elaine",
                lora_path="minimax_h3_image/characters/Elaine_H3.safetensors",
                trigger="Elaine361",
                eyes="light hazel eyes",
                hair="long voluminous wavy blonde hair",
                skin="fair skin with a light tan",
                body="an English woman in her mid-20s with a confident, polished presence",
                upper="a cream textured blazer with gold buttons",
                notes="H3 character LoRA; activation word Elaine361",
            ),
        ),
        (
            "fu.yaml",
            character_yaml(
                id_="fu",
                name="Fu",
                lora_path="minimax_h3_image/characters/Fu_H3.safetensors",
                trigger="Fu361",
                eyes="dark brown eyes",
                hair="long dark hair with blonde highlights and face-framing layers",
                skin="fair East Asian skin",
                body="a Chinese woman in her mid-20s with a calm, attentive expression",
                upper="a cream wrap blouse with a deep V neckline",
                notes="H3 character LoRA; activation word Fu361",
            ),
        ),
        (
            "lynda.yaml",
            character_yaml(
                id_="lynda",
                name="Lynda",
                lora_path="minimax_h3_image/characters/Lynda_H3.safetensors",
                trigger="Lynda361",
                eyes="blue-green eyes",
                hair="long sunlit blonde hair",
                skin="sun-warmed fair skin",
                body="an American woman in her mid-20s with a gentle, relaxed presence",
                upper="a light summer blouse",
                lower="casual shorts",
                notes="H3 character LoRA; activation word Lynda361",
            ),
        ),
        (
            "vivian.yaml",
            character_yaml(
                id_="vivian",
                name="Vivian",
                lora_path="minimax_h3_image/characters/Vivian_H3.safetensors",
                trigger="Vivian361",
                eyes="dark brown eyes",
                hair="long straight black hair with a side part",
                skin="fair East Asian skin",
                body="a fourth-generation East Asian American woman in her mid-20s with a clever, independent look",
                upper="a cream slip dress with thin straps",
                notes="H3 character LoRA; activation word Vivian361",
            ),
        ),
        (
            "pixxie.yaml",
            character_yaml(
                id_="pixxie",
                name="Pixxie",
                lora_path="minimax_h3_image/characters/pixxie_MiniMax.safetensors",
                trigger="pixxi3",
                eyes="blue eyes",
                hair="blonde hair with pink streaks, worn in high pigtails",
                skin="fair skin",
                body="an athletic young woman with a superhero physique",
                upper="a white crop-top corset with pink lacing down the center",
                lower="tight white pants with a vertical pink stripe on the outer seam",
                footwear="calf-high white boots with pink laces",
                accessories="a pink leather collar with a small solid red heart pendant, long white fingerless gloves, and a pink leather belt with a solid red heart buckle",
                notes="H3 character LoRA; activation word pixxi3",
            ),
        ),
        (
            "sakura.yaml",
            character_yaml(
                id_="sakura",
                name="Sakura",
                lora_path="minimax_h3_image/characters/Sakura_H3.safetensors",
                trigger="Sakura361",
                eyes="warm brown eyes",
                hair="long dark brown hair with soft face-framing layers",
                skin="warm medium skin with a light tan",
                body="a Japanese-American woman in her mid-20s with a friendly, fashion-conscious collegiate presence",
                upper="a trendy late-90s outfit from a Houston Galleria boutique",
                notes="H3 character LoRA; activation word Sakura361",
            ),
        ),
        (
            "aurora.yaml",
            character_yaml(
                id_="aurora",
                name="Aurora",
                lora_path="minimax_h3_image/characters/aurora-the-sorceress-minimax-h3-image-base.safetensors",
                trigger="Aur0ra",
                eyes="blue eyes",
                hair="long blonde hair",
                skin="fair skin",
                body="a high-fantasy sorceress with arcane power and a calm, self-possessed bearing",
                upper="ornate mage robes with mystical embroidery and layered fabrics",
                notes="Sorceress Aurora H3 LoRA; try weight 0.7–1.0; activation word Aur0ra",
            ),
        ),
    ]
    for filename, text in characters:
        write(CARDS / "characters" / filename, text)

    styles = [
        ("80s_fantasy_movie.yaml", "80s_fantasy_movie", "80s Fantasy Movie", "minimax_h3_image/style/80sFantasyMovieMiniMaxH3Image.safetensors", "ArsMovieStill, 80s Fantasy Movie Still", ["cinematic", "80s", "fantasy"]),
        ("dc_80s_glamour_noir.yaml", "dc_80s_glamour_noir", "DC 80s Glamour Noir", "minimax_h3_image/style/DC_80s_Glamour_Noir_[MinimaxH3Image][GPT6.2SolMed][Trigger=DC80SGLANOIR,][Rank32]_v1.safetensors", "DC80SGLANOIR,", ["noir", "80s", "glamour"]),
        ("dc_sci_fi.yaml", "dc_sci_fi", "DC Sci-Fi", "minimax_h3_image/style/DC_Sci-Fi_[MinimaxH3Image][Gpt4.1Captioned][Trigger=DCS1F1.][Rank32]_v1.safetensors", "DCSC1F1.", ["sci-fi"]),
        ("hero_shooter_3d_cg.yaml", "hero_shooter_3d_cg", "Hero Shooter 3D CG", "minimax_h3_image/style/hero_shooter_3d_cg_h3_v1.safetensors", "", ["3d", "cg"]),
        ("midjourney.yaml", "midjourney", "Midjourney Style", "minimax_h3_image/style/midjourney_v1.safetensors", "midjourney", ["illustration"]),
        ("midjourney_anime.yaml", "midjourney_anime", "Midjourney Anime", "minimax_h3_image/style/midJourneyAnimeMinimaxH3_v1.safetensors", "", ["anime", "illustration"]),
        ("flat_anime.yaml", "flat_anime", "Anime Flat Style", "minimax_h3_image/style/Minimax Image - Flat Style.safetensors", "", ["anime", "flat"]),
        ("ps_gpt_image.yaml", "ps_gpt_image", "GPT Image 2.6 Style", "minimax_h3_image/style/Ps-gpt-2-6-style_000003600.safetensors", "", ["illustration"]),
        ("semi_real.yaml", "semi_real", "pwSemi Style", "minimax_h3_image/style/semi-v2_copy.safetensors", "", ["semi-real"]),
        ("70s_horror.yaml", "70s_horror", "70s Horror Movie", "minimax_h3_image/style/70sHorrorH3Image.safetensors", "ArsMovieStill, movie still from a 1970s horror movie,", ["horror", "70s", "cinematic"]),
        ("70s_sci_fi.yaml", "70s_sci_fi", "70s Sci-Fi", "minimax_h3_image/style/70sSciFiMiniMaxH3Image.safetensors", "", ["sci-fi", "70s"]),
        ("biederer.yaml", "biederer", "Biederer Illustration", "minimax_h3_image/style/bierderMiniMaxH3Image.safetensors", "biederer", ["illustration"]),
        ("dnd_darkest_fantasy.yaml", "dnd_darkest_fantasy", "DnD Darkest Fantasy", "minimax_h3_image/style/DnDDarkestFantasyMiniMaxH3Image.safetensors", "dnddarkestfantasy", ["fantasy", "dark"]),
        ("h3i_blender_vinpara.yaml", "h3i_blender_vinpara", "Blender Vinpara 3D", "minimax_h3_image/style/h3i_blender_vinpara.safetensors", "A 3d render", ["3d"]),
        *[
            (
                f"hoodgrade2_{variant}.yaml",
                f"hoodgrade2_{variant}",
                f"Hoodgrade {variant}",
                HOODGRADE2_LORA,
                f"hoodgrade {variant}",
                ["cinematic", "color"],
            )
            for variant in HOODGRADE2_VARIANTS
        ],
        ("m3_image_unlocked.yaml", "m3_image_unlocked", "M3 Image Unlocked", "minimax_h3_image/style/M3_image_unlocked_V1.safetensors", "", ["utility"]),
        ("ow_style.yaml", "ow_style", "Overwatch Style", "minimax_h3_image/style/OWStyle_MMH3_V2.safetensors", "OWStyle", ["3d", "game"]),
        ("rigid3d.yaml", "rigid3d", "Rigid3D Style", "minimax_h3_image/style/Rigid3D Style - Minimax Image.safetensors", "rigid3d style", ["3d"]),
        ("toonworldm.yaml", "toonworldm", "Toon World M", "minimax_h3_image/style/toonworldm_h3image_ep18.safetensors", "toonworldmstyle", ["toon"]),
        ("h3_noise_fix_v2.yaml", "h3_noise_fix_v2", "H3 Noise Fix v2", "minimax_h3_image/other/h3_noise_fix_v2_lora.safetensors", "", ["utility", "quality"], 0.6),
    ]
    for row in styles:
        filename, id_, name, path, trigger, tags, *rest = row
        weight = float(rest[0]) if rest else 1.0
        write(
            CARDS / "styles" / filename,
            style_yaml(id_=id_, name=name, lora_path=path, trigger=trigger, tags=tags, weight=weight),
        )

    style_prompts = [
        ("skip.yaml", "skip", "None", "", ["none"], "Leave style phrase empty; rely on scene text and LoRAs only."),
        ("photographic.yaml", "photographic", "Photographic", "A photorealistic photograph with natural skin texture, real-world lighting, and camera-like depth of field.", ["realistic", "photo"], ""),
        ("cinematic_photo.yaml", "cinematic_photo", "Cinematic photo", "A cinematic photograph with shallow depth of field, controlled film grain, and balanced movie-still color.", ["realistic", "cinematic"], ""),
        ("fantasy_movie_still.yaml", "fantasy_movie_still", "80s fantasy movie still", "An 1980s fantasy movie still with practical lighting, visible film grain, and warm painted cinematic color.", ["cinematic", "80s", "fantasy"], ""),
        ("glamour_noir.yaml", "glamour_noir", "80s glamour noir", "An 80s glamour-noir photograph with hard rim light, deep shadows, glossy highlights, and saturated night color.", ["noir", "80s"], ""),
        ("sci_fi.yaml", "sci_fi", "Sci-fi cinematic", "A cinematic science-fiction still with practical set lighting, metallic surfaces, and cool atmospheric haze.", ["sci-fi"], ""),
        ("hero_shooter_cg.yaml", "hero_shooter_cg", "Hero-shooter 3D CG", "AAA 3D in-game CG with clean character rendering, sharp costume materials, and dramatic game-cinematic lighting.", ["3d", "cg"], ""),
        ("midjourney_illustration.yaml", "midjourney_illustration", "Midjourney illustration", "A polished Midjourney-style illustration with rich detail, dramatic lighting, and painterly texture.", ["illustration"], ""),
        ("anime.yaml", "anime", "Anime", "A detailed anime illustration with clean linework, expressive eyes, and stylized color.", ["anime"], ""),
        ("flat_anime.yaml", "flat_anime", "Flat anime", "A flat anime style with bold shapes, limited shading, and clean graphic color.", ["anime", "flat"], ""),
        ("semi_real.yaml", "semi_real", "Semi-realistic", "A semi-realistic digital portrait with believable skin, stylized features, and soft studio light.", ["semi-real"], ""),
        ("studio_portrait.yaml", "studio_portrait", "Studio portrait", "A clean studio portrait with soft key light, gentle fill, and a simple seamless backdrop.", ["portrait"], ""),
        ("3d_realistic.yaml", "3d_realistic", "3D realistic", "A photorealistic 3D render with physically based materials, pore-level skin subsurface scattering, accurate fabric weave and metal reflections, and soft key light with natural contact shadows.", ["3d", "realistic"], ""),
        ("3d_fake.yaml", "3d_fake", "3D fake", "An overtly synthetic 3D look with smooth plastic skin, hard specular highlights, simplified geometry, saturated toy-like color, and flat even fill light that reads clearly as digital rather than photographic.", ["3d", "synthetic"], ""),
        ("3d_pixar.yaml", "3d_pixar", "3D Pixar", "Feature-animation 3D in the Pixar tradition—rounded sculptural forms, expressive proportions, warm subsurface skin, groomed hair clumps, rich saturated environments, and soft cinematic rim light with gentle ambient bounce.", ["3d", "pixar", "animation"], ""),
        ("3d_erotic.yaml", "3d_erotic", "3D erotic", "A polished sensual 3D illustration with smooth sculpted anatomy, glossy skin highlights along curves, intimate soft side lighting, shallow depth of field, and detailed material rendering on skin and fabric.", ["3d", "erotic"], ""),
        ("anime_hentai.yaml", "anime_hentai", "Anime Hentai", "Explicit Japanese anime art with clean cel shading, large detailed eyes, precise linework on body and costume, saturated flat color blocks, and sharp glossy highlight accents on skin and hair.", ["anime", "hentai"], ""),
        ("comic.yaml", "comic", "Comic", "Western comic-book illustration with bold black ink outlines, flat or halftone color fills, cross-hatched shadow areas, high-contrast lighting, and graphic clarity suited to a printed page.", ["comic", "illustration"], ""),
        ("toon.yaml", "toon", "Toon", "Classic cartoon rendering with thick black outlines, flat cel colors, simplified rounded shapes, exaggerated proportions, and bright even lighting with minimal gradients.", ["toon", "cartoon"], ""),
        ("two_point_five_d.yaml", "two_point_five_d", "2.5D", "A two-and-a-half-D anime-game look that blends painted 2D faces with cel-shaded limbs, soft volumetric gradients on clothing, layered atmospheric depth, and crisp rim highlights that suggest form without full photoreal 3D.", ["2.5d", "anime"], ""),
    ]
    for filename, id_, name, prompt, tags, notes in style_prompts:
        write(CARDS / "style_prompts" / filename, prompt_yaml(id_=id_, name=name, prompt=prompt, tags=tags, notes=notes))

    write(
        CARDS / "base_prompts" / "FEMALE_IMAGE.yaml",
        base_yaml(
            id_="FEMALE_IMAGE",
            name="Female image",
            prompt=(
                "The image is a character scene of a beautiful young girl, 18yo, with perfect smooth skin and skin colored lips.\n"
                "<style_prompt>\n"
                "<perspective>\n"
                "<extra>"
            ),
            tags=["female", "image"],
            notes="MiniMax H3 Image base; fill character, clothing, pose, and setting through Assemble Character Prompt (NL).",
        ),
    )
    write(
        CARDS / "base_prompts" / "MALE_IMAGE.yaml",
        base_yaml(
            id_="MALE_IMAGE",
            name="Male image",
            prompt=(
                "The image is a character scene of one man.\n"
                "<style_prompt>\n"
                "<perspective>\n"
                "<extra>"
            ),
            tags=["male", "image"],
            notes="MiniMax H3 Image base for a male character.",
        ),
    )
    write(
        CARDS / "checkpoints" / "minimax_h3_image_int8.yaml",
        checkpoint_yaml(
            id_="minimax_h3_image_int8",
            name="MiniMax H3 Image int8",
            checkpoint="minimax/minimax_h3_image_pruned_int8_convrot.safetensors",
            tags=["minimax_h3_image", "int8"],
            notes="Default H3 Image recipe: euler / simple, 6 steps, CFG 1. DiT lives in models/diffusion_models.",
        ),
    )
    write(
        CARDS / "checkpoints" / "minimax_h3_image_w4a8.yaml",
        checkpoint_yaml(
            id_="minimax_h3_image_w4a8",
            name="MiniMax H3 Image w4a8",
            checkpoint="minimax/minimax_h3_image_pruned_w4a8.safetensors",
            tags=["minimax_h3_image", "w4a8"],
            notes="Smaller H3 Image DiT variant; same sampler defaults as the int8 card.",
        ),
    )
    print(f"Wrote MiniMax H3 cards under {CARDS}")


if __name__ == "__main__":
    main()
