"""HTTP routes for substrate and style LoRA card UIs."""

from __future__ import annotations

from typing import Any

from .card_catalog_cache import invalidate_catalog, patch_catalog_favorites, request_refresh_flag
from .lora_library import card_from_lora, list_loras, resolve_lora_info, resolve_lora_preview
from ..generic.style_cards import (
    CARD_TYPES,
    delete_style_card,
    dump_style_card,
    list_style_cards,
    load_favorite_paths,
    load_style_card,
    normalize_style_card,
    parse_style_card_yaml,
    read_style_card_text,
    resolve_style_card_preview_image,
    sanitize_style_card_relative_path,
    save_style_card,
    save_style_card_yaml,
    set_style_card_favorite,
)

_ROUTES_REGISTERED = False


def _json_error(web: Any, message: str, status: int = 400) -> Any:
    """Return a JSON error response."""
    return web.json_response({"error": message}, status=status)


def _require_card_type(card_type: str) -> str:
    """Validate a substrate or style card type path segment."""
    if card_type not in CARD_TYPES:
        raise ValueError(f"Unknown card type: {card_type}")
    return card_type


def register_style_routes() -> None:
    """Register substrate and style card API routes on the ComfyUI prompt server."""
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

    @routes.get("/artsy_stages/style_cards/{card_type}")
    async def get_style_cards(request: Any) -> Any:
        try:
            card_type = _require_card_type(str(request.match_info.get("card_type", "")))
            refresh = request_refresh_flag(request.rel_url.query.get("refresh", ""))
            include_template = str(request.rel_url.query.get("include_template", "1")).strip().lower() not in {
                "0",
                "false",
                "no",
            }
            return web.json_response(
                list_style_cards(card_type, refresh=refresh, include_template=include_template)
            )
        except ValueError as exc:
            return _json_error(web, str(exc), 400)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 500)

    @routes.get("/artsy_stages/style_cards/{card_type}/item")
    async def get_style_card_item(request: Any) -> Any:
        relative_path = str(request.rel_url.query.get("path", "")).strip()
        try:
            card_type = _require_card_type(str(request.match_info.get("card_type", "")))
            card = load_style_card(card_type, relative_path)
        except FileNotFoundError as exc:
            return _json_error(web, str(exc), 404)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        return web.json_response({
            "path": relative_path.replace("\\", "/"),
            "card": card,
            "yaml": read_style_card_text(card_type, relative_path),
        })

    @routes.post("/artsy_stages/style_cards/{card_type}/preview")
    async def preview_style_card(request: Any) -> Any:
        try:
            card_type = _require_card_type(str(request.match_info.get("card_type", "")))
            payload = await request.json()
        except ValueError as exc:
            return _json_error(web, str(exc), 400)
        except Exception:
            return _json_error(web, "Request body must be JSON.")
        if not isinstance(payload, dict):
            return _json_error(web, "Request body must be a JSON object.")
        try:
            if isinstance(payload.get("yaml"), str):
                card = normalize_style_card(card_type, parse_style_card_yaml(payload["yaml"]))
            else:
                raw = payload.get("card") if isinstance(payload.get("card"), dict) else {}
                card = normalize_style_card(card_type, raw)
            return web.json_response({
                "card": card,
                "yaml": dump_style_card(card_type, card),
            })
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)

    @routes.post("/artsy_stages/style_cards/{card_type}/item")
    async def save_style_card_item(request: Any) -> Any:
        try:
            card_type = _require_card_type(str(request.match_info.get("card_type", "")))
            payload = await request.json()
        except ValueError as exc:
            return _json_error(web, str(exc), 400)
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
                relative_path = sanitize_style_card_relative_path(folder, filename)
            if isinstance(yaml_text, str):
                saved = save_style_card_yaml(card_type, relative_path, yaml_text, overwrite=overwrite)
            else:
                saved = save_style_card(
                    card_type,
                    relative_path,
                    card if isinstance(card, dict) else {},
                    overwrite=overwrite,
                )
        except FileExistsError as exc:
            return _json_error(web, str(exc), 409)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        invalidate_catalog(f"style_cards:{card_type}")
        return web.json_response({
            "path": saved,
            "card": load_style_card(card_type, saved),
            "yaml": read_style_card_text(card_type, saved),
        })

    @routes.post("/artsy_stages/style_cards/{card_type}/favorite")
    async def set_favorite(request: Any) -> Any:
        try:
            card_type = _require_card_type(str(request.match_info.get("card_type", "")))
            payload = await request.json()
        except ValueError as exc:
            return _json_error(web, str(exc), 400)
        except Exception:
            return _json_error(web, "Request body must be JSON.")
        if not isinstance(payload, dict):
            return _json_error(web, "Request body must be a JSON object.")
        relative_path = str(payload.get("path") or "").strip()
        favorite = bool(payload.get("favorite", False))
        try:
            state = set_style_card_favorite(card_type, relative_path, favorite)
        except FileNotFoundError as exc:
            return _json_error(web, str(exc), 404)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        patch_catalog_favorites(f"style_cards:{card_type}", load_favorite_paths(card_type))
        return web.json_response({"path": relative_path.replace("\\", "/"), "favorite": state})

    @routes.get("/artsy_stages/loras")
    async def get_loras(_request: Any) -> Any:
        try:
            return web.json_response(list_loras())
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 500)

    @routes.get("/artsy_stages/loras/item")
    async def get_lora_item(request: Any) -> Any:
        relative_path = str(request.rel_url.query.get("path", "")).strip()
        try:
            info = resolve_lora_info(relative_path)
            card = card_from_lora(relative_path)
        except FileNotFoundError as exc:
            return _json_error(web, str(exc), 404)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        return web.json_response({"lora": info, "card": card})

    @routes.get("/artsy_stages/style_cards/{card_type}/image")
    async def get_style_card_image(request: Any) -> Any:
        relative_path = str(request.rel_url.query.get("path", "")).strip()
        try:
            card_type = _require_card_type(str(request.match_info.get("card_type", "")))
            image_path = resolve_style_card_preview_image(card_type, relative_path)
        except FileNotFoundError as exc:
            return _json_error(web, str(exc), 404)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        return web.FileResponse(image_path)

    @routes.get("/artsy_stages/loras/preview")
    async def get_lora_preview(request: Any) -> Any:
        relative_path = str(request.rel_url.query.get("path", "")).strip()
        try:
            image_path = resolve_lora_preview(relative_path)
        except FileNotFoundError as exc:
            return _json_error(web, str(exc), 404)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        return web.FileResponse(image_path)

    @routes.post("/artsy_stages/style_cards/{card_type}/delete")
    async def delete_style_card_item(request: Any) -> Any:
        try:
            card_type = _require_card_type(str(request.match_info.get("card_type", "")))
            payload = await request.json()
        except ValueError as exc:
            return _json_error(web, str(exc), 400)
        except Exception:
            return _json_error(web, "Request body must be JSON.")
        if not isinstance(payload, dict):
            return _json_error(web, "Request body must be a JSON object.")
        relative_path = str(payload.get("path") or "").strip()
        try:
            deleted = delete_style_card(card_type, relative_path)
        except FileNotFoundError as exc:
            return _json_error(web, str(exc), 404)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        invalidate_catalog(f"style_cards:{card_type}")
        return web.json_response(deleted)

    _ROUTES_REGISTERED = True
