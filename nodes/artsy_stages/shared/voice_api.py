"""HTTP routes for the voice card picker UI."""

from __future__ import annotations

from typing import Any

from .card_catalog_cache import patch_catalog_favorites, request_refresh_flag
from ..generic.voice_cards import (
    load_favorite_paths,
    load_voice_card,
    list_voice_cards,
    resolve_voice_card_audio_file,
    set_voice_card_favorite,
)

_ROUTES_REGISTERED = False


def _json_error(web: Any, message: str, status: int = 400) -> Any:
    return web.json_response({"error": message}, status=status)


def register_voice_routes() -> None:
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

    @routes.get("/artsy_stages/voice_cards")
    async def get_voice_cards(request: Any) -> Any:
        refresh = request_refresh_flag(request.rel_url.query.get("refresh", ""))
        try:
            return web.json_response(list_voice_cards(refresh=refresh))
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 500)

    @routes.get("/artsy_stages/voice_cards/item")
    async def get_voice_card_item(request: Any) -> Any:
        relative_path = str(request.rel_url.query.get("path", "")).strip()
        try:
            card = load_voice_card(relative_path)
        except FileNotFoundError as exc:
            return _json_error(web, str(exc), 404)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        return web.json_response({
            "path": relative_path.replace("\\", "/"),
            "card": card,
        })

    @routes.get("/artsy_stages/voice_cards/audio")
    async def get_voice_card_audio(request: Any) -> Any:
        relative_path = str(request.rel_url.query.get("path", "")).strip()
        try:
            audio_path = resolve_voice_card_audio_file(relative_path)
        except FileNotFoundError as exc:
            return _json_error(web, str(exc), 404)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        return web.FileResponse(audio_path)

    @routes.post("/artsy_stages/voice_cards/favorite")
    async def set_voice_favorite(request: Any) -> Any:
        try:
            payload = await request.json()
        except Exception:
            return _json_error(web, "Request body must be JSON.")
        if not isinstance(payload, dict):
            return _json_error(web, "Request body must be a JSON object.")
        relative_path = str(payload.get("path") or "").strip()
        favorite = bool(payload.get("favorite", False))
        try:
            state = set_voice_card_favorite(relative_path, favorite)
        except FileNotFoundError as exc:
            return _json_error(web, str(exc), 404)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        patch_catalog_favorites("voice_cards", load_favorite_paths())
        return web.json_response({"path": relative_path.replace("\\", "/"), "favorite": state})

    _ROUTES_REGISTERED = True