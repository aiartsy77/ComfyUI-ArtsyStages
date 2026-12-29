"""One-off generator for default Krea 2 character cards (run manually when LoRAs change)."""

from __future__ import annotations

from pathlib import Path

PACK_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = PACK_ROOT / "cards" / "krea2" / "characters"


def lora_tag(relative: str, weight: float = 1.0) -> str:
    stem = relative.replace("\\", "/").removesuffix(".safetensors")
    return f"<lora:{stem}:{weight:g}>"


def card_yaml(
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
    notes: str = "",
    extra: str = "",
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

accessories: ""

extra: "{extra}"
extra_negative: ""

locations:
  default_lora: ""
  list:
    - ""

tags:
  - krea2
  - character
notes: "{notes}"
"""


def main() -> None:
    cards: list[tuple[str, str]] = [
        (
            "ada_wong.yaml",
            card_yaml(
                id_="ada_wong",
                name="Ada Wong (RE4)",
                lora_path="krea2/characters/ada_wong_k2.safetensors",
                trigger="wom1n",
                eyes="dark brown eyes",
                hair="short black hair with side-swept bangs",
                skin="fair skin",
                body="Chinese woman with a calm, mysterious expression and poised stance",
                upper="red halter dress with black trim",
                lower="high slit skirt",
                footwear="black ankle strap heels",
                notes="Civitai trigger wom1n; include Chinese/Asian in natural-language traits",
            ),
        ),
        (
            "aerith_gainsborough.yaml",
            card_yaml(
                id_="aerith_gainsborough",
                name="Aerith Gainsborough (FF7 Remake)",
                lora_path="krea2/characters/AerithGainsborough_Konan.safetensors",
                trigger="Aerith Gainsborough",
                eyes="green eyes",
                hair="long wavy chestnut brown hair in a braided ponytail with a pink ribbon",
                skin="fair skin",
                body="gentle young woman with an open, kind expression",
                upper="pink cropped jacket over a red and yellow sundress",
                footwear="brown sandals",
            ),
        ),
        (
            "hana_choi.yaml",
            card_yaml(
                id_="hana_choi",
                name="Hana Choi",
                lora_path="krea2/characters/h4n4-ch01-k.safetensors",
                trigger="H4N4 CH01, Hana choi",
                eyes="dark eyes",
                hair="long black hair with vivid pink tips",
                skin="fair skin",
                body="young Chinese woman with a calm, confident posture",
                upper="fitted black crop top",
                lower="high-waisted jeans",
                footwear="white sneakers",
            ),
        ),
        (
            "ismeria.yaml",
            card_yaml(
                id_="ismeria",
                name="Ismeria",
                lora_path="krea2/characters/ismeria.safetensors",
                trigger="ismeria",
                eyes="blue eyes",
                hair="long straight platinum blonde hair",
                skin="fair skin",
                body="slender young woman with delicate features and a soft expression",
                upper="fitted white blouse",
                lower="high-waisted navy skirt",
                footwear="low-heeled pumps",
                notes="formerly blonde-190 (ismeria) KREA2",
            ),
        ),
        (
            "jasmine.yaml",
            card_yaml(
                id_="jasmine_disney",
                name="Jasmine (Disney)",
                lora_path="krea2/characters/jasmine.safetensors",
                trigger="pr-jasmine",
                eyes="brown eyes",
                hair="long thick black hair",
                skin="warm olive skin",
                body="Princess Jasmine inspired look with regal posture and expressive eyes",
                upper="teal off-shoulder crop top",
                lower="matching harem pants with gold trim",
                footwear="bare feet with anklet",
            ),
        ),
        (
            "jenna361.yaml",
            card_yaml(
                id_="jenna361",
                name="Jenna361",
                lora_path="krea2/characters/jenna361.safetensors",
                trigger="Jenna361",
                eyes="hazel eyes",
                hair="shoulder-length tousled auburn hair",
                skin="fair freckled skin",
                body="90s-inspired college girl with a playful, candid energy",
                upper="cropped university sweatshirt",
                lower="denim shorts",
                footwear="chunky sneakers",
                notes="modelspec trigger Jenna361",
            ),
        ),
        (
            "lady_jessica.yaml",
            card_yaml(
                id_="lady_jessica",
                name="Lady Jessica (Dune)",
                lora_path="krea2/characters/LadyJessica_Konan.safetensors",
                trigger="Jessica",
                eyes="brown eyes",
                hair="long wavy brown hair",
                skin="fair skin",
                body="noble woman with a serene, composed bearing",
                upper="dark flowing dress with a high collar",
                footwear="elegant heels",
            ),
        ),
        (
            "lara_croft.yaml",
            card_yaml(
                id_="lara_croft",
                name="Lara Croft",
                lora_path="krea2/characters/Woomy 7 - Lara Croft.safetensors",
                trigger="Lara Croft",
                eyes="almond-shaped brown eyes",
                hair="brown hair in a loose ponytail with bangs framing her face",
                skin="light skin with faint freckles",
                body="adventurer with a fit athletic build and determined expression",
                upper="fitted teal tank top",
                lower="khaki cargo shorts",
                footwear="brown hiking boots",
                notes="Woomy 7 Lara Croft",
            ),
        ),
        (
            "lysavelle.yaml",
            card_yaml(
                id_="lysavelle",
                name="Lysavelle",
                lora_path="krea2/characters/lysavelle.safetensors",
                trigger="lysavelle",
                eyes="green eyes",
                hair="wavy golden blonde hair past her shoulders",
                skin="light skin with a faint glow",
                body="elegant young woman with a poised, aristocratic presence",
                upper="emerald cocktail dress with thin straps",
                footwear="strappy gold heels",
                notes="formerly blonde-209 (lysavelle) KREA2",
            ),
        ),
        (
            "mulan_ruidx.yaml",
            card_yaml(
                id_="mulan_ruidx",
                name="Mulan (RuiDX / ML4NRDX)",
                lora_path="krea2/characters/ML4NRDX.safetensors",
                trigger="ML4NRDX, (Mulan Movie Style)",
                eyes="dark brown eyes",
                hair="long straight black hair with parted bangs",
                skin="warm tan skin",
                body="young Chinese woman with a confident, athletic build inspired by the Mulan movie design",
                upper="red and gold hanfu-inspired top with wide sleeves",
                lower="dark fitted pants",
                footwear="simple cloth shoes",
                notes="LoRA file ML4NRDX; formerly 10_Character_KREA2__Mulan_Style-RuiDX_3D",
            ),
        ),
        (
            "momiji.yaml",
            card_yaml(
                id_="momiji_ng2b",
                name="Momiji (NINJA GAIDEN 2 Black)",
                lora_path="krea2/characters/Momiji_RSF996.safetensors",
                trigger="momiji",
                eyes="sharp brown eyes",
                hair="short silver-white hair",
                skin="pale skin",
                body="athletic kunoichi with a fierce, focused expression",
                upper="fitted navy ninja top",
                lower="matching tactical pants and tabi",
                footwear="black combat boots",
                notes="formerly Momiji_NG2B_Krea2_RSF996_v1",
            ),
        ),
        (
            "olga_discordia.yaml",
            card_yaml(
                id_="olga_discordia",
                name="Olga Discordia (Kuroinu)",
                lora_path="krea2/characters/olga discordia kuroinu krea 2.safetensors",
                trigger="0lgad1sc0rd1a",
                eyes="golden eyes",
                hair="long flowing black hair",
                skin="dark elf skin with purple undertones",
                body="tall dark-skinned elf woman with pointed ears, heavy earrings, and an imposing bust",
                upper="ornate black and gold dress with a deep neckline",
                footwear="thigh-high boots",
                notes="trigger tag 0lgad1sc0rd1a",
            ),
        ),
        (
            "pocahontas.yaml",
            card_yaml(
                id_="pocahontas",
                name="Pocahontas (Disney)",
                lora_path="krea2/characters/Pocahontas_Konan.safetensors",
                trigger="pocahontas",
                eyes="dark brown eyes",
                hair="long straight black hair flowing behind her",
                skin="tan skin",
                body="Native American woman with a strong, graceful presence",
                upper="tan buckskin dress with turquoise necklace",
                footwear="bare feet",
            ),
        ),
        (
            "rapunzel.yaml",
            card_yaml(
                id_="rapunzel_adult",
                name="Rapunzel (adult)",
                lora_path="krea2/characters/rapunzel_krea2.safetensors",
                trigger="rpncdlt_perso",
                eyes="green eyes",
                hair="extremely long wavy golden blonde hair",
                skin="fair skin",
                body="adult Rapunzel with soft realistic features and gentle expression",
                upper="lavender medieval-style dress with puff sleeves",
                footwear="brown sandals",
            ),
        ),
        (
            "tifa_lockhart.yaml",
            card_yaml(
                id_="tifa_lockhart",
                name="Tifa Lockhart (improved likeness)",
                lora_path="krea2/characters/Tifa-L-800.safetensors",
                trigger="TifaLockhart",
                eyes="red eyes",
                hair="long dark brown hair in a low ponytail",
                skin="fair skin",
                body="athletic young woman with toned arms and a confident stance",
                upper="white crop top with black suspenders",
                lower="black pleated mini skirt",
                footwear="red boots and gloves",
                notes="formerly Tifa-L-800_000003200",
            ),
        ),
        (
            "tifa_lockhart_remake.yaml",
            card_yaml(
                id_="tifa_lockhart_remake",
                name="Tifa Lockhart (FF7 Remake)",
                lora_path="krea2/characters/TifaLockhart_Konan.safetensors",
                trigger="Tifa Lockhart",
                eyes="bright reddish-brown eyes",
                hair="long dark brown hair tied in a low dolphin-tail ponytail",
                skin="fair skin",
                body="athletic young woman with a warm, determined expression",
                upper="white crop top with black suspenders",
                lower="black pleated mini skirt",
                footwear="red gloves and boots",
            ),
        ),
        (
            "tifa_purple_dress.yaml",
            card_yaml(
                id_="tifa_purple_dress",
                name="Tifa (purple dress)",
                lora_path="krea2/characters/tifalockhart_tifasPurpleDress.safetensors",
                trigger="Tifa Lockhart, TifaLockhart",
                eyes="red eyes",
                hair="long black hair with side-swept bangs",
                skin="fair skin",
                body="Tifa Lockhart in a purple minidress",
                upper="sleeveless short purple dress and a lace choker",
                footwear="purple high heels",
            ),
        ),
    ]
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for filename, text in cards:
        (OUT_DIR / filename).write_text(text, encoding="utf-8")
    print(f"Wrote {len(cards)} cards to {OUT_DIR}")


if __name__ == "__main__":
    main()