"""HTTP routes for the checkpoint card picker UI."""

from __future__ import annotations

from typing import Any

from .card_catalog_cache import invalidate_catalog, patch_catalog_favorites, request_refresh_flag
from ..krea2.checkpoint_cards import (
    delete_checkpoint_card,
    dump_checkpoint_card,
    list_checkpoint_cards,
    load_checkpoint_card,
    load_favorite_paths,
    normalize_checkpoint_card,
    parse_checkpoint_card_yaml,
    read_checkpoint_card_text,
    sanitize_checkpoint_card_relative_path,
    save_checkpoint_card,
    save_checkpoint_card_yaml,
    set_checkpoint_card_favorite,
)

_ROUTES_REGISTERED = False


def _json_error(web: Any, message: str, status: int = 400) -> Any:
    """Return a JSON error response."""
    return web.json_response({"error": message}, status=status)


def register_checkpoint_routes() -> None:
    """Register checkpoint card API routes on the ComfyUI prompt server."""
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

    @routes.get("/artsy_stages/checkpoint_cards")
    async def get_checkpoint_cards(request: Any) -> Any:
        refresh = request_refresh_flag(request.rel_url.query.get("refresh", ""))
        include_template = str(request.rel_url.query.get("include_template", "1")).strip().lower() not in {
            "0",
            "false",
            "no",
        }
        family = str(request.rel_url.query.get("family", "")).strip()
        try:
            return web.json_response(
                list_checkpoint_cards(refresh=refresh, include_template=include_template, family=family)
            )
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 500)

    @routes.get("/artsy_stages/checkpoint_cards/item")
    async def get_checkpoint_card_item(request: Any) -> Any:
        relative_path = str(request.rel_url.query.get("path", "")).strip()
        family = str(request.rel_url.query.get("family", "")).strip()
        try:
            card = load_checkpoint_card(relative_path, family=family)
        except FileNotFoundError as exc:
            return _json_error(web, str(exc), 404)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        return web.json_response({
            "path": relative_path.replace("\\", "/"),
            "card": card,
            "yaml": read_checkpoint_card_text(relative_path, family=family),
        })

    @routes.post("/artsy_stages/checkpoint_cards/preview")
    async def preview_checkpoint_card(request: Any) -> Any:
        try:
            payload = await request.json()
        except Exception:
            return _json_error(web, "Request body must be JSON.")
        if not isinstance(payload, dict):
            return _json_error(web, "Request body must be a JSON object.")
        try:
            if isinstance(payload.get("yaml"), str):
                card = normalize_checkpoint_card(parse_checkpoint_card_yaml(payload["yaml"]))
            else:
                raw = payload.get("card") if isinstance(payload.get("card"), dict) else {}
                card = normalize_checkpoint_card(raw)
            return web.json_response({
                "card": card,
                "yaml": dump_checkpoint_card(card),
            })
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)

    @routes.post("/artsy_stages/checkpoint_cards/item")
    async def save_checkpoint_card_item(request: Any) -> Any:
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
        family = str(payload.get("family") or "").strip()
        try:
            if not relative_path:
                relative_path = sanitize_checkpoint_card_relative_path(folder, filename)
            if isinstance(yaml_text, str):
                saved = save_checkpoint_card_yaml(
                    relative_path,
                    yaml_text,
                    overwrite=overwrite,
                    family=family,
                )
            else:
                saved = save_checkpoint_card(
                    relative_path,
                    card if isinstance(card, dict) else {},
                    overwrite=overwrite,
                    family=family,
                )
        except FileExistsError as exc:
            return _json_error(web, str(exc), 409)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        invalidate_catalog("checkpoint_cards")
        return web.json_response({
            "path": saved,
            "card": load_checkpoint_card(saved, family=family),
            "yaml": read_checkpoint_card_text(saved, family=family),
        })

    @routes.post("/artsy_stages/checkpoint_cards/favorite")
    async def set_favorite(request: Any) -> Any:
        try:
            payload = await request.json()
        except Exception:
            return _json_error(web, "Request body must be JSON.")
        if not isinstance(payload, dict):
            return _json_error(web, "Request body must be a JSON object.")
        relative_path = str(payload.get("path") or "").strip()
        family = str(payload.get("family") or "").strip()
        favorite = bool(payload.get("favorite", False))
        try:
            state = set_checkpoint_card_favorite(relative_path, favorite, family=family)
        except FileNotFoundError as exc:
            return _json_error(web, str(exc), 404)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        patch_catalog_favorites("checkpoint_cards", load_favorite_paths())
        return web.json_response({"path": relative_path.replace("\\", "/"), "favorite": state})

    @routes.post("/artsy_stages/checkpoint_cards/delete")
    async def delete_checkpoint_card_item(request: Any) -> Any:
        try:
            payload = await request.json()
        except Exception:
            return _json_error(web, "Request body must be JSON.")
        if not isinstance(payload, dict):
            return _json_error(web, "Request body must be a JSON object.")
        relative_path = str(payload.get("path") or "").strip()
        family = str(payload.get("family") or "").strip()
        try:
            deleted = delete_checkpoint_card(relative_path, family=family)
        except FileNotFoundError as exc:
            return _json_error(web, str(exc), 404)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        invalidate_catalog("checkpoint_cards")
        return web.json_response({"path": deleted})

    _ROUTES_REGISTERED = True
