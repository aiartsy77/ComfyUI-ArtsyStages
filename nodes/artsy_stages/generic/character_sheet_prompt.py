"""Assemble a MiniMax H3 Image character-sheet prompt from sheet fields."""

from __future__ import annotations

from typing import Any

SUBJECT_CHOICES = ("woman", "man")
REFERENCE_MODE_CHOICES = ("none", "picture_1", "picture_1_2", "picture_1_2_3", "picture_1_2_3_4")
_REFERENCE_COUNTS = {
    "none": 0,
    "picture_1": 1,
    "picture_1_2": 2,
    "picture_1_2_3": 3,
    "picture_1_2_3_4": 4,
}
SIXTH_PANEL_CHOICES = ("accessories", "footwear")

DEFAULT_APPEARANCE = (
    "beautiful young blonde woman with a ponytail, warm skin, large round breasts, and earrings"
)
DEFAULT_CLOTHING = (
    "blue top with flower pattern and cross laced over her cleavage, cotton black miniskirt"
)
DEFAULT_FOOTWEAR = "black high heels"
DEFAULT_ACCESSORIES = "earrings"
DEFAULT_EXPRESSION_FRONT = "warm closed-mouth smile with slight cheek lift"
DEFAULT_EXPRESSION_ANGLE = "serious expression with a slight frown, brow slightly lowered, jaw set"
DEFAULT_EXPRESSION_PROFILE = "neutral relaxed mouth"
DEFAULT_STYLE = (
    "Crisp digital character illustration in a model-sheet convention: clean edges, "
    "smooth controlled shading, accurate anatomy, and faithful small clothing and accessory detail."
)

_SUBJECTS: dict[str, dict[str, str]] = {
    "woman": {
        "noun": "woman",
        "subject": "she",
        "object": "her",
        "possessive": "her",
        "person": "She",
    },
    "man": {
        "noun": "man",
        "subject": "he",
        "object": "him",
        "possessive": "his",
        "person": "He",
    },
}


def _as_text(value: Any) -> str:
    """Coerce a value to a stripped string."""
    if value is None:
        return ""
    return str(value).strip()


def _sentence(text: str) -> str:
    """Return text as a sentence with a trailing period when needed."""
    cleaned = _as_text(text)
    if not cleaned:
        return ""
    if cleaned[-1] in ".!?":
        return cleaned
    return f"{cleaned}."


def _subject_words(subject: str) -> dict[str, str]:
    """Return pronoun set for the chosen subject."""
    key = _as_text(subject).lower()
    if key not in _SUBJECTS:
        key = "woman"
    return _SUBJECTS[key]


def _reference_intro(
    *,
    reference_mode: str,
    words: dict[str, str],
    appearance: str,
    reference_notes: str = "",
) -> str:
    """Open the prompt with identity and any loaded reference pictures."""
    noun = words["noun"]
    look = _as_text(appearance) or f"the {noun} described below"
    mode = _as_text(reference_mode) or "none"
    count = _REFERENCE_COUNTS.get(mode, 0)
    if count <= 0:
        return (
            f"The image is a character reference sheet of one {noun}: {look}. "
            "No reference picture is used; draw identity, clothing, footwear, and accessories from the descriptions in this prompt."
        )
    parts = [
        f"The target image is a single finished character reference sheet of one {noun}: {look}.",
        "The written fields in this prompt define the character.",
    ]
    for index in range(1, count + 1):
        parts.append(
            f"<Picture {index}> is a reference image for this sheet. "
            "Use visible details from it that belong to this character, clothing, footwear, or accessories."
        )
    parts.append(
        "Do not copy a reference picture's pose, cropping, panel layout, or background. "
        "Where a reference disagrees with the written fields, follow the written fields unless Overrides says otherwise."
    )
    notes = _as_text(reference_notes)
    if notes:
        parts.append(_sentence(notes))
    return " ".join(parts)


def _wardrobe_block(
    *,
    words: dict[str, str],
    clothing: str,
    footwear: str,
    accessories: str,
) -> str:
    """Describe clothing, footwear, and accessories that every figure panel must keep."""
    possessive = words["possessive"]
    chunks: list[str] = []
    if _as_text(clothing):
        chunks.append(f"{possessive.capitalize()} clothing is {_as_text(clothing)}.")
    if _as_text(footwear):
        chunks.append(
            f"{possessive.capitalize()} footwear is {_as_text(footwear)}. "
            "Full-body panels show these shoes completely, including soles or heels when the view allows."
        )
    if _as_text(accessories):
        chunks.append(f"{possessive.capitalize()} accessories are {_as_text(accessories)}.")
    return " ".join(chunks)


def _sixth_panel_text(
    *,
    sixth_panel: str,
    words: dict[str, str],
    clothing: str,
    footwear: str,
    accessories: str,
) -> str:
    """Describe the sixth panel as an accessory flat-lay or a footwear close-up."""
    possessive = words["possessive"]
    if _as_text(sixth_panel) == "footwear":
        shoes = _as_text(footwear) or f"{possessive} footwear"
        return (
            "Row two, column three, close-up of the feet and footwear on the same pale gray floor: "
            f"both feet wear {shoes}, framed from mid-calf down, shoes fully visible, "
            "soft short shadows to the lower right, no other objects."
        )
    items: list[str] = []
    if _as_text(accessories):
        items.append(_as_text(accessories))
    if _as_text(footwear):
        items.append(_as_text(footwear))
    if _as_text(clothing):
        items.append(f"the clothing pieces ({_as_text(clothing)})")
    item_text = ", ".join(items) if items else f"{possessive} key clothing and accessories"
    return (
        "Row two, column three, accessories study on the same pale gray floor: a flat-lay without a person, "
        f"arranging {item_text} with even spacing so each item is fully visible and not overlapping, "
        "soft short shadows to the lower right."
    )


def build_character_sheet_prompt(
    *,
    subject: str = "woman",
    reference_mode: str = "none",
    appearance: str = DEFAULT_APPEARANCE,
    clothing: str = DEFAULT_CLOTHING,
    footwear: str = DEFAULT_FOOTWEAR,
    accessories: str = DEFAULT_ACCESSORIES,
    expression_front: str = DEFAULT_EXPRESSION_FRONT,
    expression_angle: str = DEFAULT_EXPRESSION_ANGLE,
    expression_profile: str = DEFAULT_EXPRESSION_PROFILE,
    sixth_panel: str = "accessories",
    unseen_parts: str = "",
    overrides: str = "",
    style: str = DEFAULT_STYLE,
    extra: str = "",
    reference_notes: str = "",
    override_prompt: str = "",
) -> str:
    """Build the finished character-sheet prompt, or return a non-empty override."""
    override = _as_text(override_prompt)
    if override:
        return override
    words = _subject_words(subject)
    person = words["person"]
    possessive = words["possessive"]
    subject_pronoun = words["subject"]
    front_expr = _as_text(expression_front) or DEFAULT_EXPRESSION_FRONT
    angle_expr = _as_text(expression_angle) or DEFAULT_EXPRESSION_ANGLE
    profile_expr = _as_text(expression_profile) or DEFAULT_EXPRESSION_PROFILE
    paragraphs = [
        _reference_intro(
            reference_mode=reference_mode,
            words=words,
            appearance=appearance,
            reference_notes=reference_notes,
        ),
        (
            "The layout is a square canvas with two rows and three columns of equal portrait panels; "
            "each panel is taller than it is wide in a two-to-three proportion, separated by thin uniform "
            "light gray gutters, with no title bar and no captions. Every figure panel uses the same soft "
            "studio setup: seamless pale warm gray backdrop, even diffused light from slightly above the "
            "camera, and soft short shadows under the chin and feet. The same person, hair, body, clothing, "
            "footwear, and accessories appear in every figure panel."
        ),
        _wardrobe_block(
            words=words,
            clothing=clothing,
            footwear=footwear,
            accessories=accessories,
        ),
    ]
    unseen = _as_text(unseen_parts)
    if unseen:
        paragraphs.append(
            "These parts are missing or cropped in the reference pictures and must still appear as described: "
            f"{_sentence(unseen)}"
        )
    changed = _as_text(overrides)
    if changed:
        paragraphs.append(
            "Overrides that replace the matching details from the reference pictures: "
            f"{_sentence(changed)} Keep every other visible identity and clothing detail from the references."
        )
    paragraphs.extend(
        [
            (
                "Row one, column one, head and shoulders straight toward the camera: framed from mid-chest up, "
                f"shoulders level, gaze into the lens, {front_expr}."
            ),
            (
                "Row one, column two, head and shoulders in three-quarter view turned toward screen right: "
                f"same crop, {angle_expr}, eyes focused forward-right."
            ),
            (
                "Row one, column three, head and shoulders in clean left-facing profile: "
                f"{profile_expr}, clear silhouette of nose, lips, and chin, eye looking straight ahead along the profile."
            ),
            (
                f"Row two, column one, full body front view: {person} stands facing the camera, "
                "feet in the described footwear, arms relaxed slightly away from the sides, "
                "entire figure from hair to shoes visible."
            ),
            (
                f"Row two, column two, full body back view: {person} stands with {possessive} back to the camera, "
                f"head level, arms at sides, full figure from crown to heels, back of the hair and clothing readable. "
                f"{subject_pronoun.capitalize()} remains the same person as the front view."
            ),
            _sixth_panel_text(
                sixth_panel=sixth_panel,
                words=words,
                clothing=clothing,
                footwear=footwear,
                accessories=accessories,
            ),
            _sentence(style) or _sentence(DEFAULT_STYLE),
        ]
    )
    extra_text = _as_text(extra)
    if extra_text:
        paragraphs.append(_sentence(extra_text))
    paragraphs.append("The image contains no text, letters, or numbers anywhere on the sheet.")
    return " ".join(part for part in paragraphs if part)


class CharacterSheetPrompt:
    """Build a six-panel character reference sheet prompt for MiniMax H3 Image."""

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "subject": (list(SUBJECT_CHOICES), {"default": "woman"}),
                "reference_mode": (
                    list(REFERENCE_MODE_CHOICES),
                    {
                        "default": "none",
                        "tooltip": "How many Picture loaders are in use, in order. Any reference image is fine. none is text-to-image.",
                    },
                ),
                "appearance": (
                    "STRING",
                    {"default": DEFAULT_APPEARANCE, "multiline": True},
                ),
                "clothing": (
                    "STRING",
                    {"default": DEFAULT_CLOTHING, "multiline": True},
                ),
                "footwear": (
                    "STRING",
                    {
                        "default": DEFAULT_FOOTWEAR,
                        "multiline": True,
                        "tooltip": "Always describe shoes here, even when a reference crop does not show them.",
                    },
                ),
                "accessories": (
                    "STRING",
                    {"default": DEFAULT_ACCESSORIES, "multiline": True},
                ),
                "expression_front": (
                    "STRING",
                    {"default": DEFAULT_EXPRESSION_FRONT, "multiline": False},
                ),
                "expression_angle": (
                    "STRING",
                    {"default": DEFAULT_EXPRESSION_ANGLE, "multiline": False},
                ),
                "expression_profile": (
                    "STRING",
                    {"default": DEFAULT_EXPRESSION_PROFILE, "multiline": False},
                ),
                "sixth_panel": (list(SIXTH_PANEL_CHOICES), {"default": "accessories"}),
                "unseen_parts": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": True,
                        "tooltip": "Describe anything the reference crop does not show, such as footwear or the back of a jacket.",
                    },
                ),
                "overrides": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": True,
                        "tooltip": "Replace a reference detail, for example platinum hair instead of blonde, or a red blouse instead of the blue top.",
                    },
                ),
                "style": (
                    "STRING",
                    {"default": DEFAULT_STYLE, "multiline": True},
                ),
                "extra": (
                    "STRING",
                    {"default": "", "multiline": True},
                ),
                "reference_notes": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": True,
                        "tooltip": "Optional notes on what to take from each Picture, for example Picture 2 is a boot close-up.",
                    },
                ),
            },
            "optional": {
                "override_prompt": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": True,
                        "tooltip": "If this is filled, it replaces the assembled sheet prompt.",
                    },
                ),
            },
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("prompt",)
    FUNCTION = "build"
    CATEGORY = "ArtsyStages/Prompt"
    DESCRIPTION = (
        "Assemble a square six-panel character reference sheet prompt. "
        "Fill appearance, clothing, footwear, expressions, unseen parts, and overrides. "
        "Set reference_mode to how many Picture images are loaded. Any reference image is fine."
    )

    def build(
        self,
        subject: str = "woman",
        reference_mode: str = "none",
        appearance: str = DEFAULT_APPEARANCE,
        clothing: str = DEFAULT_CLOTHING,
        footwear: str = DEFAULT_FOOTWEAR,
        accessories: str = DEFAULT_ACCESSORIES,
        expression_front: str = DEFAULT_EXPRESSION_FRONT,
        expression_angle: str = DEFAULT_EXPRESSION_ANGLE,
        expression_profile: str = DEFAULT_EXPRESSION_PROFILE,
        sixth_panel: str = "accessories",
        unseen_parts: str = "",
        overrides: str = "",
        style: str = DEFAULT_STYLE,
        extra: str = "",
        reference_notes: str = "",
        override_prompt: str = "",
    ) -> tuple[str]:
        return (
            build_character_sheet_prompt(
                subject=subject,
                reference_mode=reference_mode,
                appearance=appearance,
                clothing=clothing,
                footwear=footwear,
                accessories=accessories,
                expression_front=expression_front,
                expression_angle=expression_angle,
                expression_profile=expression_profile,
                sixth_panel=sixth_panel,
                unseen_parts=unseen_parts,
                overrides=overrides,
                style=style,
                extra=extra,
                reference_notes=reference_notes,
                override_prompt=override_prompt,
            ),
        )


NODE_CLASS_MAPPINGS: dict[str, type] = {
    "ArtsyStages_CharacterSheetPrompt": CharacterSheetPrompt,
}

NODE_DISPLAY_NAME_MAPPINGS: dict[str, str] = {
    "ArtsyStages_CharacterSheetPrompt": "Character Sheet Prompt",
}
