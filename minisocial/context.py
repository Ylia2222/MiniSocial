from __future__ import annotations

from flask import session

from minisocial.config import MAX_IMAGES_PER_POST, MAX_POST_CONTENT_LENGTH


def register_context_processors(app):
    @app.context_processor
    def inject_common():
        return {
            "MAX_POST_CONTENT_LENGTH": MAX_POST_CONTENT_LENGTH,
            "MAX_IMAGES_PER_POST": MAX_IMAGES_PER_POST,
            "current_user": {
                "id": session.get("user_id"),
                "username": session.get("username"),
                "role": session.get("role"),
            },
        }
