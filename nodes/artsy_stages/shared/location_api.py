"""HTTP routes for Illustrious and Krea 2 location card picker UIs."""

from __future__ import annotations

from typing import Any

from .card_catalog_cache import invalidate_catalog, patch_catalog_favorites, request_refresh_flag
from ..illustrious.location_cards import (
    DEFAULT_LOCATION_PROFILE,
    delete_location_card,
    dump_location_card,
    list_location_cards,
    load_favorite_paths,
    load_location_card,
    location_profile_info,
    normalize_location_card,
    parse_location_card_yaml,
    read_location_card_text,
    sanitize_location_card_relative_path,
    save_location_card,
    save_location_card_yaml,
    set_location_card_favorite,
)

_ROUTES_REGISTERED = False

LOCATION_ROUTE_SPECS: tuple[tuple[str, str], ...] = (
    ("/artsy_stages/location_cards", DEFAULT_LOCATION_PROFILE),
    ("/artsy_stages/krea2_location_cards", "krea2"),
)


def _json_error(web: Any, message: str, status: int = 400) -> Any:
    """Return a JSON error response."""
    return web.json_response({"error": message}, status=status)


def _catalog_key(profile: str) -> str:
    return location_profile_info(profile)["catalog_key"]


def _bind_location_routes(routes: Any, web: Any, *, url_prefix: str, profile: str) -> None:
    """Register CRUD routes for one location card library."""

    def load_favorites() -> set[str]:
        return load_favorite_paths(profile)

    @routes.get(url_prefix)
    async def get_location_cards(request: Any) -> Any:
        refresh = request_refresh_flag(request.rel_url.query.get("refresh", ""))
        include_template = str(request.rel_url.query.get("include_template", "1")).strip().lower() not in {
            "0",
            "false",
            "no",
        }
        try:
            return web.json_response(
                list_location_cards(profile=profile, refresh=refresh, include_template=include_template)
            )
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 500)

    @routes.get(f"{url_prefix}/item")
    async def get_location_card_item(request: Any) -> Any:
        relative_path = str(request.rel_url.query.get("path", "")).strip()
        try:
            card = load_location_card(relative_path, profile=profile)
        except FileNotFoundError as exc:
            return _json_error(web, str(exc), 404)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        return web.json_response({
            "path": relative_path.replace("\\", "/"),
            "card": card,
            "yaml": read_location_card_text(relative_path, profile=profile),
        })

    @routes.post(f"{url_prefix}/preview")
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

    @routes.post(f"{url_prefix}/item")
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
                saved = save_location_card_yaml(
                    relative_path,
                    yaml_text,
                    profile=profile,
                    overwrite=overwrite,
                )
            else:
                saved = save_location_card(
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
            "card": load_location_card(saved, profile=profile),
            "yaml": read_location_card_text(saved, profile=profile),
        })

    @routes.post(f"{url_prefix}/favorite")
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
            state = set_location_card_favorite(relative_path, favorite, profile=profile)
        except FileNotFoundError as exc:
            return _json_error(web, str(exc), 404)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        patch_catalog_favorites(_catalog_key(profile), load_favorites())
        return web.json_response({"path": relative_path.replace("\\", "/"), "favorite": state})

    @routes.post(f"{url_prefix}/delete")
    async def delete_location_card_item(request: Any) -> Any:
        try:
            payload = await request.json()
        except Exception:
            return _json_error(web, "Request body must be JSON.")
        if not isinstance(payload, dict):
            return _json_error(web, "Request body must be a JSON object.")
        relative_path = str(payload.get("path") or "").strip()
        try:
            deleted = delete_location_card(relative_path, profile=profile)
        except FileNotFoundError as exc:
            return _json_error(web, str(exc), 404)
        except (OSError, ValueError) as exc:
            return _json_error(web, str(exc), 400)
        invalidate_catalog(_catalog_key(profile))
        return web.json_response({"path": deleted})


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
    for url_prefix, profile in LOCATION_ROUTE_SPECS:
        _bind_location_routes(routes, web, url_prefix=url_prefix, profile=profile)
    _ROUTES_REGISTERED = True