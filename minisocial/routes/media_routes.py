from __future__ import annotations

from flask import abort, make_response, request, session

from minisocial.auth import login_required
from minisocial.config import (
    ALLOWED_IMAGE_MIME_TYPES,
    AVATAR_MIME,
    MAX_AVATAR_BYTES,
    MAX_IMAGES_PER_POST,
    PIXEL_ART_SIZE,
)
from minisocial.db import get_db_connection, validate_png_dimensions


def register_routes(app):
    @app.get("/user-avatar/<int:user_id>")
    def user_avatar(user_id: int):
        with get_db_connection(app.config["DATABASE_PATH"]) as conn:
            row = conn.execute(
                """
                SELECT avatar_blob, avatar_mime, status
                FROM users
                WHERE id = ?
                """,
                (user_id,),
            ).fetchone()
        if (
            not row
            or not row["avatar_blob"]
            or row["status"] != "active"
            or row["avatar_mime"] != AVATAR_MIME
        ):
            abort(404)
        resp = make_response(row["avatar_blob"])
        resp.headers["Content-Type"] = AVATAR_MIME
        resp.headers["Cache-Control"] = "private, no-cache"
        return resp

    @app.post("/profile/avatar")
    @login_required
    def upload_avatar():
        file = request.files.get("avatar")
        if not file or not file.filename:
            abort(400)
        if file.mimetype != AVATAR_MIME:
            abort(400)
        data = file.read()
        if len(data) > MAX_AVATAR_BYTES:
            abort(400)
        if not validate_png_dimensions(data, PIXEL_ART_SIZE, PIXEL_ART_SIZE):
            abort(400)
        with get_db_connection(app.config["DATABASE_PATH"]) as conn:
            conn.execute(
                "UPDATE users SET avatar_blob = ?, avatar_mime = ? WHERE id = ?",
                (data, AVATAR_MIME, session["user_id"]),
            )
            conn.commit()
        return ("", 204)

    @app.get("/post-image/<int:post_id>/<int:slot>")
    def post_image(post_id: int, slot: int):
        if slot < 0 or slot >= MAX_IMAGES_PER_POST:
            abort(404)
        with get_db_connection(app.config["DATABASE_PATH"]) as conn:
            row = conn.execute(
                """
                SELECT pi.image_blob, pi.image_mime, p.author_state
                FROM post_images pi
                JOIN posts p ON p.id = pi.post_id
                WHERE pi.post_id = ? AND pi.position = ?
                """,
                (post_id, slot),
            ).fetchone()
        if (
            not row
            or row["image_blob"] is None
            or row["image_mime"] not in ALLOWED_IMAGE_MIME_TYPES
            or row["author_state"] != "active"
        ):
            abort(404)
        resp = make_response(row["image_blob"])
        resp.headers["Content-Type"] = row["image_mime"]
        resp.headers["Cache-Control"] = "public, max-age=3600"
        return resp
