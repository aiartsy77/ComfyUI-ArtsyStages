"""HTTP routes for Illustrious and Krea 2 character card picker UIs."""

from __future__ import annotations

from typing import Any

from .card_catalog_cache import invalidate_catalog, patch_catalog_favorites, request_refresh_flag
from ..illustrious.cards import (
    DEFAULT_CHARACTER_PROFILE,
    character_profile_info,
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

CHARACTER_ROUTE_SPECS: tuple[tuple[str, str], ...] = (
    ("/artsy_stages/character_cards", DEFAULT_CHARACTER_PROFILE),
    ("/artsy_stages/krea2_character_cards", "krea2"),
    ("/artsy_stages/minimax_h3_image_character_cards", "minimax_h3_image"),
)


def _json_error(web: Any, message: str, status: int = 400) -> Any:
    """Return a JSON error response."""
    return web.json_response({"error": message}, status=status)


def _catalog_key(profile: str) -> str:
    return character_profile_info(profile)["catalog_key"]


def _bind_character_routes(routes: Any, web: Any, *, url_prefix: str, profile: str) -> None:
    """Register CRUD routes for one character card library."""

    def load_favorites() -> set[str]:
        return load_favorite_paths(profile)

    @routes.get(url_prefix)
    async def get_character_cards(request: Any) -> Any:
        refresh = request_refresh_flag(request.rel_url.query.get("refresh", ""))
        include_template = str(request.rel_url.query.get("include_template", "1")).strip().lower() not in {
            "0",
            "false",
            "no",
        }
        try:
            return web.json_response(
                list_character_cards(
                    profile=profile,
                    refresh=refresh,
                    include_template=include_template,
                )
            )
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 500)

    @routes.get(f"{url_prefix}/item")
    async def get_character_card_item(request: Any) -> Any:
        relative_path = str(request.rel_url.query.get("path", "")).strip()
        try:
            card = load_character_card(relative_path, profile=profile)
        except FileNotFoundError as exc:
            return _json_error(web, str(exc), 404)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        return web.json_response({
            "path": relative_path.replace("\\", "/"),
            "card": card,
            "yaml": read_character_card_text(relative_path, profile=profile),
        })

    @routes.post(f"{url_prefix}/item")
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
                saved = save_character_card_yaml(
                    relative_path,
                    yaml_text,
                    profile=profile,
                    overwrite=overwrite,
                )
            else:
                saved = save_character_card(
                    relative_path,
                    card if isinstance(card, dict) else {},
                    profile=profile,
                    overwrite=overwrite,
                )
        except FileExistsError as exc:
            return _json_error(web, str(exc), 409)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        invalidate_catalog(_catalog_key(profile))
        return web.json_response({
            "path": saved,
            "card": load_character_card(saved, profile=profile),
            "yaml": read_character_card_text(saved, profile=profile),
        })

    @routes.post(f"{url_prefix}/favorite")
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
            state = set_card_favorite(relative_path, favorite, profile=profile)
        except FileNotFoundError as exc:
            return _json_error(web, str(exc), 404)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        patch_catalog_favorites(_catalog_key(profile), load_favorites())
        return web.json_response({"path": relative_path.replace("\\", "/"), "favorite": state})

    @routes.post(f"{url_prefix}/delete")
    async def delete_character_card_item(request: Any) -> Any:
        try:
            payload = await request.json()
        except Exception:
            return _json_error(web, "Request body must be JSON.")
        if not isinstance(payload, dict):
            return _json_error(web, "Request body must be a JSON object.")
        relative_path = str(payload.get("path") or "").strip()
        try:
            deleted = delete_character_card(relative_path, profile=profile)
        except FileNotFoundError as exc:
            return _json_error(web, str(exc), 404)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        invalidate_catalog(_catalog_key(profile))
        return web.json_response({"path": deleted})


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
    for url_prefix, profile in CHARACTER_ROUTE_SPECS:
        _bind_character_routes(routes, web, url_prefix=url_prefix, profile=profile)
    _ROUTES_REGISTERED = True