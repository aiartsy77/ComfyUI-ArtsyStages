"""HTTP routes for the location card picker UI."""

from __future__ import annotations

from typing import Any

from .card_catalog_cache import invalidate_catalog, patch_catalog_favorites, request_refresh_flag
from ..illustrious.location_cards import (
    delete_location_card,
    dump_location_card,
    list_location_cards,
    load_favorite_paths,
    load_location_card,
    normalize_location_card,
    parse_location_card_yaml,
    read_location_card_text,
    sanitize_location_card_relative_path,
    save_location_card,
    save_location_card_yaml,
    set_location_card_favorite,
)

_ROUTES_REGISTERED = False


def _json_error(web: Any, message: str, status: int = 400) -> Any:
    """Return a JSON error response."""
    return web.json_response({"error": message}, status=status)


def register_location_routes() -> None:
    """Register location card API routes on the ComfyUI prompt server."""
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

    @routes.get("/artsy_stages/location_cards")
    async def get_location_cards(request: Any) -> Any:
        refresh = request_refresh_flag(request.rel_url.query.get("refresh", ""))
        include_template = str(request.rel_url.query.get("include_template", "1")).strip().lower() not in {
            "0",
            "false",
            "no",
        }
        try:
            return web.json_response(
                list_location_cards(refresh=refresh, include_template=include_template)
            )
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 500)

    @routes.get("/artsy_stages/location_cards/item")
    async def get_location_card_item(request: Any) -> Any:
        relative_path = str(request.rel_url.query.get("path", "")).strip()
        try:
            card = load_location_card(relative_path)
        except FileNotFoundError as exc:
            return _json_error(web, str(exc), 404)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        return web.json_response({
            "path": relative_path.replace("\\", "/"),
            "card": card,
            "yaml": read_location_card_text(relative_path),
        })

    @routes.post("/artsy_stages/location_cards/preview")
    async def preview_location_card(request: Any) -> Any:
        try:
            payload = await request.json()
        except Exception:
            return _json_error(web, "Request body must be JSON.")
        if not isinstance(payload, dict):
            return _json_error(web, "Request body must be a JSON object.")
        try:
            if isinstance(payload.get("yaml"), str):
                card = normalize_location_card(parse_location_card_yaml(payload["yaml"]))
            else:
                raw = payload.get("card") if isinstance(payload.get("card"), dict) else {}
                card = normalize_location_card(raw)
            return web.json_response({
                "card": card,
                "yaml": dump_location_card(card),
            })
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)

    @routes.post("/artsy_stages/location_cards/item")
    async def save_location_card_item(request: Any) -> Any:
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
                relative_path = sanitize_location_card_relative_path(folder, filename)
            if isinstance(yaml_text, str):
                saved = save_location_card_yaml(relative_path, yaml_text, overwrite=overwrite)
            else:
                saved = save_location_card(
                    relative_path,
                    card if isinstance(card, dict) else {},
                    overwrite=overwrite,
                )
        except FileExistsError as exc:
            return _json_error(web, str(exc), 409)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        invalidate_catalog("location_cards")
        return web.json_response({
            "path": saved,
            "card": load_location_card(saved),
            "yaml": read_location_card_text(saved),
        })

    @routes.post("/artsy_stages/location_cards/favorite")
    async def set_favorite(request: Any) -> Any:
        try:
            payload = await request.json()
        except Exception:
            return _json_error(web, "Request body must be JSON.")
        if not isinstance(payload, dict):
            return _json_error(web, "Request body must be a JSON object.")
        relative_path = str(payload.get("path") or "").strip()
        favorite = bool(payload.get("favorite", False))
        try:
            state = set_location_card_favorite(relative_path, favorite)
        except FileNotFoundError as exc:
            return _json_error(web, str(exc), 404)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        patch_catalog_favorites("location_cards", load_favorite_paths())
        return web.json_response({"path": relative_path.replace("\\", "/"), "favorite": state})

    @routes.post("/artsy_stages/location_cards/delete")
    async def delete_location_card_item(request: Any) -> Any:
        try:
            payload = await request.json()
        except Exception:
            return _json_error(web, "Request body must be JSON.")
        if not isinstance(payload, dict):
            return _json_error(web, "Request body must be a JSON object.")
        relative_path = str(payload.get("path") or "").strip()
        try:
            deleted = delete_location_card(relative_path)
        except FileNotFoundError as exc:
            return _json_error(web, str(exc), 404)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        invalidate_catalog("location_cards")
        return web.json_response({"path": deleted})

    _ROUTES_REGISTERED = True
