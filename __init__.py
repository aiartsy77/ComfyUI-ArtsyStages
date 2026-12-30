"""ComfyUI entry point for the ArtsyStages custom node pack."""

from .nodes import NODE_CLASS_MAPPINGS, NODE_DISPLAY_NAME_MAPPINGS
from .nodes.artsy_stages.shared.api import register_routes
from .nodes.artsy_stages.shared.scene_api import register_scene_routes
from .nodes.artsy_stages.shared.style_api import register_style_routes
from .nodes.artsy_stages.shared.clothing_api import register_clothing_routes
from .nodes.artsy_stages.shared.location_api import register_location_routes
from .nodes.artsy_stages.shared.review_api import register_review_routes
from .nodes.artsy_stages.shared.resolution_api import register_resolution_routes
from .nodes.artsy_stages.shared.archetype_api import register_archetype_routes
from .nodes.artsy_stages.shared.checkpoint_api import register_checkpoint_routes
from .nodes.artsy_stages.shared.voice_api import register_voice_routes
from .nodes.artsy_stages.shared.save_api import register_save_routes

WEB_DIRECTORY = "./js"
register_routes()
register_scene_routes()
register_style_routes()
register_clothing_routes()
register_location_routes()
register_review_routes()
register_resolution_routes()
register_archetype_routes()
register_checkpoint_routes()
register_voice_routes()
register_save_routes()

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS", "WEB_DIRECTORY"]
