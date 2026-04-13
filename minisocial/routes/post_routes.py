from __future__ import annotations

from datetime import datetime
from urllib.parse import urlparse

from flask import flash, jsonify, redirect, request, session, url_for

from minisocial.auth import current_user_can_manage_post, login_required
from minisocial.config import (
    ALLOWED_IMAGE_MIME_TYPES,
    MAX_IMAGES_PER_POST,
    MAX_IMAGE_URL_LENGTH,
    MAX_POST_CONTENT_LENGTH,
    MAX_POST_IMAGE_BYTES,
)
from minisocial.db import get_db_connection
from minisocial.services.feed import toggle_post_like


def _is_http_url(value: str) -> bool:
    try:
        parsed = urlparse(value)
    except Exception:
        return False
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _detect_image_mime(data: bytes) -> str | None:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if data.startswith(b"RIFF") and len(data) >= 12 and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def register_routes(app):
    @app.post("/create-post")
    @login_required
    def create_post():
        content = request.form.get("content", "").strip()
        if not content or len(content) > MAX_POST_CONTENT_LENGTH:
            flash("Некорректный текст поста.", "error")
            return redirect(url_for("feed_newest"))

        now = datetime.utcnow().isoformat(timespec="seconds")
        gallery = []
        for idx in range(MAX_IMAGES_PER_POST):
            kind = request.form.get(f"gallery_kind_{idx}", "").strip()
            file = request.files.get(f"gallery_file_{idx}")
            if file and file.filename:
                data = file.read()
                if len(data) > MAX_POST_IMAGE_BYTES:
                    flash("Одно из загруженных изображений превышает допустимый размер.", "error")
                    return redirect(url_for("feed_newest"))
                detected_mime = _detect_image_mime(data)
                file_mime = (file.mimetype or "").split(";")[0].strip().lower()
                accepted_mime = detected_mime or file_mime
                if accepted_mime not in ALLOWED_IMAGE_MIME_TYPES:
                    flash("Неподдерживаемый формат изображения.", "error")
                    return redirect(url_for("feed_newest"))
                gallery.append(
                    {
                        "position": idx,
                        "image_url": None,
                        "image_blob": data,
                        "image_mime": accepted_mime,
                    }
                )
                continue

            value = request.form.get(f"gallery_url_{idx}", "").strip()
            if kind == "url" or ((not kind) and value):
                value = request.form.get(f"gallery_url_{idx}", "").strip()
                if not value or len(value) > MAX_IMAGE_URL_LENGTH or not _is_http_url(value):
                    flash("Одна из ссылок на изображение некорректна.", "error")
                    return redirect(url_for("feed_newest"))
                gallery.append(
                    {
                        "position": idx,
                        "image_url": value,
                        "image_blob": None,
                        "image_mime": None,
                    }
                )

        if len(gallery) > MAX_IMAGES_PER_POST:
            flash("Слишком много изображений в галерее.", "error")
            return redirect(url_for("feed_newest"))

        with get_db_connection(app.config["DATABASE_PATH"]) as conn:
            cursor = conn.execute(
                """
                INSERT INTO posts(author_id, author_name_snapshot, author_state, content, likes, created_at, updated_at)
                VALUES (?, ?, 'active', ?, 0, ?, ?)
                """,
                (session["user_id"], session["username"], content, now, now),
            )
            post_id = cursor.lastrowid
            for item in gallery:
                conn.execute(
                    """
                    INSERT INTO post_images(post_id, position, image_blob, image_mime, image_url)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (post_id, item["position"], item["image_blob"], item["image_mime"], item["image_url"]),
                )
            conn.commit()

        flash("Пост опубликован.", "success")
        return redirect(url_for("feed_newest"))

    @app.post("/delete-post/<int:post_id>")
    @login_required
    def delete_post(post_id: int):
        with get_db_connection(app.config["DATABASE_PATH"]) as conn:
            post = conn.execute("SELECT * FROM posts WHERE id = ?", (post_id,)).fetchone()
            if not post:
                flash("Пост не найден.", "error")
                return redirect(url_for("feed_newest"))
            if not current_user_can_manage_post(post):
                flash("У вас нет прав на удаление этого поста.", "error")
                return redirect(url_for("feed_newest"))
            conn.execute("DELETE FROM posts WHERE id = ?", (post_id,))
            conn.commit()
        flash("Пост удален.", "success")
        return redirect(url_for("feed_newest"))

    @app.post("/like-post/<int:post_id>")
    @login_required
    def like_post(post_id: int):
        toggle_post_like(post_id, session["user_id"])
        return redirect(request.referrer or url_for("feed_newest"))

    @app.post("/api/posts/<int:post_id>/like")
    @login_required
    def like_post_api(post_id: int):
        with get_db_connection(app.config["DATABASE_PATH"]) as conn:
            exists = conn.execute("SELECT id FROM posts WHERE id = ?", (post_id,)).fetchone()
        if not exists:
            return jsonify({"ok": False, "error": "not_found"}), 404
        liked, likes = toggle_post_like(post_id, session["user_id"])
        return jsonify({"ok": True, "likes": likes, "liked": liked})
