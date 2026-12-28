"""HTTP routes for the clothing card picker UI."""

from __future__ import annotations

from typing import Any

from .card_catalog_cache import invalidate_catalog, patch_catalog_favorites, request_refresh_flag
from ..illustrious.clothing_cards import (
    card_from_clothing_lora,
    delete_clothing_card,
    dump_clothing_card,
    list_clothing_cards,
    load_clothing_card,
    load_favorite_paths,
    normalize_clothing_card,
    parse_clothing_card_yaml,
    read_clothing_card_text,
    sanitize_clothing_card_relative_path,
    save_clothing_card,
    save_clothing_card_yaml,
    set_clothing_card_favorite,
)
from .lora_library import resolve_lora_info

_ROUTES_REGISTERED = False


def _json_error(web: Any, message: str, status: int = 400) -> Any:
    """Return a JSON error response."""
    return web.json_response({"error": message}, status=status)


def register_clothing_routes() -> None:
    """Register clothing card API routes on the ComfyUI prompt server."""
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

    @routes.get("/artsy_stages/clothing_cards")
    async def get_clothing_cards(request: Any) -> Any:
        refresh = request_refresh_flag(request.rel_url.query.get("refresh", ""))
        include_template = str(request.rel_url.query.get("include_template", "1")).strip().lower() not in {
            "0",
            "false",
            "no",
        }
        try:
            return web.json_response(
                list_clothing_cards(refresh=refresh, include_template=include_template)
            )
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 500)

    @routes.get("/artsy_stages/clothing_cards/item")
    async def get_clothing_card_item(request: Any) -> Any:
        relative_path = str(request.rel_url.query.get("path", "")).strip()
        try:
            card = load_clothing_card(relative_path)
        except FileNotFoundError as exc:
            return _json_error(web, str(exc), 404)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        return web.json_response({
            "path": relative_path.replace("\\", "/"),
            "card": card,
            "yaml": read_clothing_card_text(relative_path),
        })

    @routes.post("/artsy_stages/clothing_cards/preview")
    async def preview_clothing_card(request: Any) -> Any:
        try:
            payload = await request.json()
        except Exception:
            return _json_error(web, "Request body must be JSON.")
        if not isinstance(payload, dict):
            return _json_error(web, "Request body must be a JSON object.")
        try:
            if isinstance(payload.get("yaml"), str):
                card = normalize_clothing_card(parse_clothing_card_yaml(payload["yaml"]))
            else:
                raw = payload.get("card") if isinstance(payload.get("card"), dict) else {}
                card = normalize_clothing_card(raw)
            return web.json_response({
                "card": card,
                "yaml": dump_clothing_card(card),
            })
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)

    @routes.post("/artsy_stages/clothing_cards/item")
    async def save_clothing_card_item(request: Any) -> Any:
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
                relative_path = sanitize_clothing_card_relative_path(folder, filename)
            if isinstance(yaml_text, str):
                saved = save_clothing_card_yaml(relative_path, yaml_text, overwrite=overwrite)
            else:
                saved = save_clothing_card(
                    relative_path,
                    card if isinstance(card, dict) else {},
                    overwrite=overwrite,
                )
        except FileExistsError as exc:
            return _json_error(web, str(exc), 409)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        invalidate_catalog("clothing_cards")
        return web.json_response({
            "path": saved,
            "card": load_clothing_card(saved),
            "yaml": read_clothing_card_text(saved),
        })

    @routes.post("/artsy_stages/clothing_cards/favorite")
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
            state = set_clothing_card_favorite(relative_path, favorite)
        except FileNotFoundError as exc:
            return _json_error(web, str(exc), 404)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        patch_catalog_favorites("clothing_cards", load_favorite_paths())
        return web.json_response({"path": relative_path.replace("\\", "/"), "favorite": state})

    @routes.post("/artsy_stages/clothing_cards/delete")
    async def delete_clothing_card_item(request: Any) -> Any:
        try:
            payload = await request.json()
        except Exception:
            return _json_error(web, "Request body must be JSON.")
        if not isinstance(payload, dict):
            return _json_error(web, "Request body must be a JSON object.")
        relative_path = str(payload.get("path") or "").strip()
        try:
            deleted = delete_clothing_card(relative_path)
        except FileNotFoundError as exc:
            return _json_error(web, str(exc), 404)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        invalidate_catalog("clothing_cards")
        return web.json_response({"path": deleted})

    @routes.get("/artsy_stages/clothing_cards/from_lora")
    async def clothing_card_from_lora(request: Any) -> Any:
        relative_path = str(request.rel_url.query.get("path", "")).strip()
        try:
            info = resolve_lora_info(relative_path)
            card = card_from_clothing_lora(relative_path)
        except FileNotFoundError as exc:
            return _json_error(web, str(exc), 404)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        return web.json_response({"lora": info, "card": card})

    _ROUTES_REGISTERED = True
