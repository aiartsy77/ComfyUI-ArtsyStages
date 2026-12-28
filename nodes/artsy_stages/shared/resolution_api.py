"""HTTP routes for the resolution reference table."""

from __future__ import annotations

from typing import Any

from ...util.resolution import PIXEL_MULTIPLE, resolution_table

_ROUTES_REGISTERED = False


def register_resolution_routes() -> None:
    """Register the resolution table route on the ComfyUI prompt server."""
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

    @instance.routes.get("/artsy_stages/resolution_table")
    async def get_resolution_table(request: Any) -> Any:
        multiple = request.rel_url.query.get("multiple", PIXEL_MULTIPLE)
        return web.json_response(resolution_table(multiple))

    _ROUTES_REGISTERED = True
