"""HTTP routes for the Review Image continue button."""

from __future__ import annotations

from typing import Any

from .review import continue_review, review_status

_ROUTES_REGISTERED = False


def _json_error(web: Any, message: str, status: int = 400) -> Any:
    """Return a JSON error response."""
    return web.json_response({"error": message}, status=status)


def register_review_routes() -> None:
    """Register Review Image API routes on the ComfyUI prompt server."""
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
    routes = instance.routes

    @routes.get("/artsy_stages/review/status")
    async def get_review_status(request: Any) -> Any:
        node_id = str(request.rel_url.query.get("node_id", "")).strip()
        if not node_id:
            return _json_error(web, "node_id is required.")
        return web.json_response(review_status(node_id))

    @routes.post("/artsy_stages/review/continue")
    async def post_review_continue(request: Any) -> Any:
        try:
            payload = await request.json()
        except Exception:
            return _json_error(web, "Request body must be JSON.")
        if not isinstance(payload, dict):
            return _json_error(web, "Request body must be a JSON object.")
        node_id = str(payload.get("node_id") or "").strip()
        if not node_id:
            return _json_error(web, "node_id is required.")
        loaded_image = str(payload.get("loaded_image") or "").strip()
        try:
            continued = continue_review(node_id, loaded_image=loaded_image)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        return web.json_response({
            "continued": continued,
            "status": review_status(node_id),
        })

    _ROUTES_REGISTERED = True
