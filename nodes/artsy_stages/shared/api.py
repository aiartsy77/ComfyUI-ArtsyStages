"""HTTP routes for the character card picker UI."""

from __future__ import annotations

from typing import Any

from .card_catalog_cache import invalidate_catalog, patch_catalog_favorites, request_refresh_flag
from ..illustrious.cards import (
    delete_character_card,
    list_character_cards,
    load_character_card,
    load_favorite_paths,
    read_character_card_text,
    sanitize_card_relative_path,
    save_character_card,
    save_character_card_yaml,
    set_card_favorite,
)

_ROUTES_REGISTERED = False


def _json_error(web: Any, message: str, status: int = 400) -> Any:
    """Return a JSON error response."""
    return web.json_response({"error": message}, status=status)


def register_routes() -> None:
    """Register character card API routes on the ComfyUI prompt server."""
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

    @routes.get("/artsy_stages/character_cards")
    async def get_character_cards(request: Any) -> Any:
        refresh = request_refresh_flag(request.rel_url.query.get("refresh", ""))
        include_template = str(request.rel_url.query.get("include_template", "1")).strip().lower() not in {
            "0",
            "false",
            "no",
        }
        try:
            return web.json_response(
                list_character_cards(refresh=refresh, include_template=include_template)
            )
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 500)

    @routes.get("/artsy_stages/character_cards/item")
    async def get_character_card_item(request: Any) -> Any:
        relative_path = str(request.rel_url.query.get("path", "")).strip()
        try:
            card = load_character_card(relative_path)
        except FileNotFoundError as exc:
            return _json_error(web, str(exc), 404)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        return web.json_response({
            "path": relative_path.replace("\\", "/"),
            "card": card,
            "yaml": read_character_card_text(relative_path),
        })

    @routes.post("/artsy_stages/character_cards/item")
    async def save_character_card_item(request: Any) -> Any:
        try:
            payload = await request.json()
        except Exception:
            return _json_error(web, "Request body must be JSON.")
        if not isinstance(payload, dict):
            return _json_error(web, "Request body must be a JSON object.")
        card = payload.get("card")
        yaml_text = payload.get("yaml")
        overwrite = bool(payload.get("overwrite", False))
        relative_path = str(payload.get("path") or "").strip()
        folder = str(payload.get("folder") or "").strip()
        filename = str(payload.get("filename") or "").strip()
        try:
            if not relative_path:
                relative_path = sanitize_card_relative_path(folder, filename)
            if isinstance(yaml_text, str):
                saved = save_character_card_yaml(relative_path, yaml_text, overwrite=overwrite)
            else:
                saved = save_character_card(
                    relative_path,
                    card if isinstance(card, dict) else {},
                    overwrite=overwrite,
                )
        except FileExistsError as exc:
            return _json_error(web, str(exc), 409)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        invalidate_catalog("character_cards")
        return web.json_response({
            "path": saved,
            "card": load_character_card(saved),
            "yaml": read_character_card_text(saved),
        })

    @routes.post("/artsy_stages/character_cards/favorite")
    async def set_character_card_favorite(request: Any) -> Any:
        try:
            payload = await request.json()
        except Exception:
            return _json_error(web, "Request body must be JSON.")
        if not isinstance(payload, dict):
            return _json_error(web, "Request body must be a JSON object.")
        relative_path = str(payload.get("path") or "").strip()
        favorite = bool(payload.get("favorite", False))
        try:
            state = set_card_favorite(relative_path, favorite)
        except FileNotFoundError as exc:
            return _json_error(web, str(exc), 404)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        patch_catalog_favorites("character_cards", load_favorite_paths())
        return web.json_response({"path": relative_path.replace("\\", "/"), "favorite": state})

    @routes.post("/artsy_stages/character_cards/delete")
    async def delete_character_card_item(request: Any) -> Any:
        try:
            payload = await request.json()
        except Exception:
            return _json_error(web, "Request body must be JSON.")
        if not isinstance(payload, dict):
            return _json_error(web, "Request body must be a JSON object.")
        relative_path = str(payload.get("path") or "").strip()
        try:
            deleted = delete_character_card(relative_path)
        except FileNotFoundError as exc:
            return _json_error(web, str(exc), 404)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        invalidate_catalog("character_cards")
        return web.json_response({"path": deleted})

    _ROUTES_REGISTERED = True
