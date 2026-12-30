"""HTTP routes for generic save profile mode lists (ComfyUI widgets)."""

from __future__ import annotations

from typing import Any

from ..generic.save import all_generic_mode_choices, generic_mode_choices
from .config import generic_save_profile_choices, normalize_save_profile

_ROUTES_REGISTERED = False


def register_save_routes() -> None:
    """Register save helper routes on the ComfyUI prompt server."""
    global _ROUTES_REGISTERED
    if _ROUTES_REGISTERED:
        return
    try:
        from aiohttp import web
        from server import PromptServer
    except ImportError:
        return
    instance = getattr(PromptServer, "instance", None)
    if instance is None:
        return

    @instance.routes.get("/artsy_stages/generic_save_modes")
    async def get_generic_save_modes(request: Any) -> Any:
        profile = normalize_save_profile(str(request.rel_url.query.get("profile", "")).strip())
        modes = generic_mode_choices(profile) if profile else all_generic_mode_choices()
        return web.json_response({"profile": profile, "modes": modes, "default": modes[0] if modes else "custom"})

    @instance.routes.get("/artsy_stages/generic_save_profiles")
    async def get_generic_save_profiles(_request: Any) -> Any:
        profiles = generic_save_profile_choices()
        return web.json_response({"profiles": profiles, "default": profiles[0] if profiles else "krea2"})

    _ROUTES_REGISTERED = True