from __future__ import annotations

from flask import session

from minisocial.auth import get_current_user
from minisocial.config import MAX_IMAGES_PER_POST, MAX_POST_CONTENT_LENGTH


def register_context_processors(app):
    @app.context_processor
    def inject_common():
        user = get_current_user()
        return {
            "MAX_POST_CONTENT_LENGTH": MAX_POST_CONTENT_LENGTH,
            "MAX_IMAGES_PER_POST": MAX_IMAGES_PER_POST,
            "current_user": {
                "id": user["id"] if user else session.get("user_id"),
                "username": user["username"] if user else session.get("username"),
                "role": user["role"] if user else session.get("role"),
            },
        }
