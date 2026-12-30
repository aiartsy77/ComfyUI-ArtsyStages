"""Generate MiniMax H3 Image YAML cards from the local LoRA library."""

from __future__ import annotations

from pathlib import Path

PACK_ROOT = Path(__file__).resolve().parents[1]
CARDS = PACK_ROOT / "cards" / "minimax_h3_image"
LORA_ROOT = Path(r"D:/ai/ComfyUI_windows_portable/ComfyUI/models/loras")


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
    ]
    for filename, id_, name, path, trigger, tags in styles:
        write(
            CARDS / "styles" / filename,
            style_yaml(id_=id_, name=name, lora_path=path, trigger=trigger, tags=tags),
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
    ]
    for filename, id_, name, prompt, tags, notes in style_prompts:
        write(CARDS / "style_prompts" / filename, prompt_yaml(id_=id_, name=name, prompt=prompt, tags=tags, notes=notes))

    write(
        CARDS / "base_prompts" / "FEMALE_IMAGE.yaml",
        base_yaml(
            id_="FEMALE_IMAGE",
            name="Female image",
            prompt=(
                "The image is a character scene of one woman.\n"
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
