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

extra: ""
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
            "mulan_ruidx.yaml",
            card_yaml(
                id_="mulan_ruidx",
                name="Mulan (RuiDX 3D)",
                lora_path="krea2/characters/10_Character_KREA2__Mulan_Style-RuiDX_3D.safetensors",
                trigger="Mulan",
                eyes="dark brown eyes",
                hair="long straight black hair in a traditional style",
                skin="warm tan skin",
                body="young Chinese woman with a confident, athletic build inspired by the Mulan movie design",
                upper="red and gold hanfu-inspired top with wide sleeves",
                lower="dark fitted pants",
                footwear="simple cloth shoes",
                notes=lora_tag("krea2/characters/10_Character_KREA2__Mulan_Style-RuiDX_3D.safetensors"),
            ),
        ),
        (
            "ismeria.yaml",
            card_yaml(
                id_="ismeria",
                name="Ismeria (blonde-190)",
                lora_path="krea2/characters/blonde-190 (ismeria) KREA2.safetensors",
                trigger="ismeria",
                eyes="blue eyes",
                hair="long straight platinum blonde hair",
                skin="fair skin",
                body="slender young woman with delicate features and a soft expression",
                upper="fitted white blouse",
                lower="high-waisted navy skirt",
                footwear="low-heeled pumps",
            ),
        ),
        (
            "lysavelle.yaml",
            card_yaml(
                id_="lysavelle",
                name="Lysavelle (blonde-209)",
                lora_path="krea2/characters/blonde-209 (lysavelle) KREA2.safetensors",
                trigger="lysavelle",
                eyes="green eyes",
                hair="wavy golden blonde hair past her shoulders",
                skin="light skin with a faint glow",
                body="elegant young woman with a poised, aristocratic presence",
                upper="emerald cocktail dress with thin straps",
                footwear="strappy gold heels",
            ),
        ),
        (
            "hana_choi.yaml",
            card_yaml(
                id_="hana_choi",
                name="Hana Choi",
                lora_path="krea2/characters/h4n4-ch01-k.safetensors",
                trigger="Hana choi",
                eyes="dark eyes",
                hair="long black hair with vivid pink tips",
                skin="fair skin",
                body="young Asian woman with a calm, confident posture",
                upper="fitted black crop top",
                lower="high-waisted jeans",
                footwear="white sneakers",
            ),
        ),
        (
            "jasmine.yaml",
            card_yaml(
                id_="jasmine_disney",
                name="Jasmine (Disney)",
                lora_path="krea2/characters/jasmine.safetensors",
                trigger="Jasmine",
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
            "momiji.yaml",
            card_yaml(
                id_="momiji_ng2b",
                name="Momiji (NINJA GAIDEN 2 Black)",
                lora_path="krea2/characters/Momiji_NG2B_Krea2_RSF996_v1.safetensors",
                trigger="Momiji",
                eyes="sharp brown eyes",
                hair="short silver-white hair",
                skin="pale skin",
                body="athletic kunoichi with a fierce, focused expression",
                upper="fitted navy ninja top",
                lower="matching tactical pants and tabi",
                footwear="black combat boots",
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
            "rapunzel.yaml",
            card_yaml(
                id_="rapunzel_adult",
                name="Rapunzel (adult)",
                lora_path="krea2/characters/rapunzel_krea2.safetensors",
                trigger="Rapunzel",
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
                name="Tifa Lockhart",
                lora_path="krea2/characters/Tifa-L-800_000003200.safetensors",
                trigger="TifaLockhart",
                eyes="red eyes",
                hair="long dark brown hair in a low ponytail",
                skin="fair skin",
                body="athletic young woman with toned arms and a confident stance",
                upper="white crop top with black suspenders",
                lower="black pleated mini skirt",
                footwear="red boots and gloves",
                notes="improved likeness Krea2 LoRA",
            ),
        ),
        (
            "tifa_purple_dress.yaml",
            card_yaml(
                id_="tifa_purple_dress",
                name="Tifa (purple dress)",
                lora_path="krea2/characters/tifalockhart_tifasPurpleDress.safetensors",
                trigger="TifaLockhart",
                eyes="brown eyes",
                hair="long brown hair in a low ponytail with red tie",
                skin="fair skin",
                body="Tifa Lockhart in an elegant evening look",
                upper="shimmering purple evening dress with bare shoulders",
                footwear="heeled sandals",
            ),
        ),
        (
            "lara_croft.yaml",
            card_yaml(
                id_="lara_croft",
                name="Lara Croft",
                lora_path="krea2/characters/Woomy 7 - Lara Croft.safetensors",
                trigger="Lara Croft",
                eyes="brown eyes",
                hair="brown hair in a loose ponytail",
                skin="light skin with faint freckles",
                body="adventurer with a fit athletic build and determined expression",
                upper="fitted teal tank top",
                lower="khaki cargo shorts",
                footwear="brown hiking boots",
                notes="Woomy 7 Lara Croft",
            ),
        ),
    ]
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for filename, text in cards:
        (OUT_DIR / filename).write_text(text, encoding="utf-8")
    print(f"Wrote {len(cards)} cards to {OUT_DIR}")


if __name__ == "__main__":
    main()