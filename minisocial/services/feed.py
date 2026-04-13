from __future__ import annotations

from datetime import datetime

from flask import current_app, session

from minisocial.config import TRENDING_DECAY_PER_HOUR, TRENDING_LIKE_WEIGHT
from minisocial.db import get_db_connection


def attach_post_galleries(conn, posts):
    if not posts:
        return
    ids = [row["id"] for row in posts]
    placeholders = ",".join(["?"] * len(ids))
    gallery_rows = conn.execute(
        f"""
        SELECT post_id, position, image_blob, image_mime, image_url
        FROM post_images
        WHERE post_id IN ({placeholders})
        ORDER BY post_id ASC, position ASC
        """,
        ids,
    ).fetchall()
    grouped = {}
    for row in gallery_rows:
        grouped.setdefault(row["post_id"], []).append(
            {
                "position": row["position"],
                "has_blob": row["image_blob"] is not None,
                "image_url": row["image_url"],
                "image_mime": row["image_mime"],
            }
        )
    for post in posts:
        post["gallery"] = grouped.get(post["id"], [])


def fetch_posts(feed_type: str):
    user_id = session.get("user_id")
    with get_db_connection(current_app.config["DATABASE_PATH"]) as conn:
        base = """
            SELECT
                posts.*,
                users.username AS live_author_username,
                users.avatar_blob AS author_avatar_blob,
                CASE WHEN users.avatar_blob IS NOT NULL THEN 1 ELSE 0 END AS author_has_avatar,
                CASE WHEN ul.id IS NOT NULL THEN 1 ELSE 0 END AS liked_by_current_user
            FROM posts
            LEFT JOIN users ON users.id = posts.author_id
            LEFT JOIN post_likes ul ON ul.post_id = posts.id AND ul.user_id = ?
        """
        if feed_type == "trending":
            query = f"""
                SELECT feed_data.*,
                ROUND(
                    feed_data.likes * {TRENDING_LIKE_WEIGHT} -
                    ((julianday('now') - julianday(feed_data.created_at)) * 24 * {TRENDING_DECAY_PER_HOUR}),
                    2
                ) AS trending_score
                FROM ({base}) AS feed_data
                ORDER BY trending_score DESC, created_at DESC, id DESC
            """
        else:
            query = f"""
                SELECT feed_data.*, NULL AS trending_score
                FROM ({base}) AS feed_data
                ORDER BY created_at DESC, id DESC
            """

        rows = [dict(r) for r in conn.execute(query, (user_id or -1,)).fetchall()]
        attach_post_galleries(conn, rows)
        return rows


def toggle_post_like(post_id: int, user_id: int):
    now = datetime.utcnow().isoformat(timespec="seconds")
    with get_db_connection(current_app.config["DATABASE_PATH"]) as conn:
        exists = conn.execute(
            "SELECT id FROM post_likes WHERE post_id = ? AND user_id = ?",
            (post_id, user_id),
        ).fetchone()
        if exists:
            conn.execute("DELETE FROM post_likes WHERE id = ?", (exists["id"],))
            conn.execute("UPDATE posts SET likes = MAX(likes - 1, 0) WHERE id = ?", (post_id,))
            liked = False
        else:
            conn.execute(
                "INSERT INTO post_likes(post_id, user_id, created_at) VALUES (?, ?, ?)",
                (post_id, user_id, now),
            )
            conn.execute("UPDATE posts SET likes = likes + 1 WHERE id = ?", (post_id,))
            liked = True
        row = conn.execute("SELECT likes FROM posts WHERE id = ?", (post_id,)).fetchone()
        conn.commit()
        return liked, int(row["likes"]) if row else 0


def count_master_accounts():
    with get_db_connection(current_app.config["DATABASE_PATH"]) as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS count FROM users WHERE role = 'master'"
        ).fetchone()
        return int(row["count"]) if row else 0
