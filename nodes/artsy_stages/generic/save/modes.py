"""Save mode lists from config.yaml per profile."""

from __future__ import annotations

from ...shared.config import (
    SAVE_PROFILE_KREA2,
    generic_save_profile_choices,
    get_save_config,
    normalize_save_profile,
    save_mode_choices,
)
from .util import as_text


def generic_mode_choices(profile: str = SAVE_PROFILE_KREA2) -> list[str]:
    """Return config modes for a generic save profile, plus custom templates."""
    names = save_mode_choices(normalize_save_profile(profile))
    if "custom" not in names:
        names.append("custom")
    return names


def all_generic_mode_choices() -> list[str]:
    """Return every mode name across generic save profiles (for combo widgets)."""
    names: list[str] = []
    for profile in generic_save_profile_choices():
        for mode in generic_mode_choices(profile):
            if mode not in names:
                names.append(mode)
    return names or generic_mode_choices(SAVE_PROFILE_KREA2)


def coerce_generic_save_mode(profile: str, mode: str) -> str:
    """Return a mode name that exists on the profile, or custom / profile default."""
    chosen_profile = normalize_save_profile(profile) or SAVE_PROFILE_KREA2
    save = get_save_config(chosen_profile)
    modes = save.get("modes") if isinstance(save.get("modes"), dict) else {}
    chosen = as_text(mode)
    default = as_text(save.get("default_mode")) or (next(iter(modes), "") if modes else "")
    if chosen == "custom":
        return "custom"
    if chosen in modes:
        return chosen
    if default in modes:
        return default
    if modes:
        return next(iter(modes))
    return "custom"


def pick_illustrious_save_mode(value: str) -> str:
    """Match a mode string to configured Illustrious save modes."""
    choices = save_mode_choices()
    if not choices:
        return as_text(value) or "collection"
    fallback = choices[0]
    clean = as_text(value)
    if clean in choices:
        return clean
    by_lower = {name.lower(): name for name in choices}
    return by_lower.get(clean.lower(), fallback)