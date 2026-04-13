from __future__ import annotations

import os
import random
from datetime import datetime

from werkzeug.security import generate_password_hash

from minisocial.db import get_db_connection, sync_post_like_counts


TRUE_VALUES = {"1", "true", "yes", "on"}
SNIPPETS = [
    "Hello MiniSocial!",
    "First pixel-art post.",
    "SQLite + Flask feels fast.",
    "Trending tab is fun.",
    "Testing emoji support 🙂",
]


def _truthy(name: str) -> bool:
    return os.getenv(name, "").strip().lower() in TRUE_VALUES


def run_demo_seed(app, auto: bool = False) -> None:
    if not _truthy("DEMO_SEED_ENABLED"):
        return

    users_count = max(2, int(os.getenv("DEMO_SEED_USERS", "4")))
    force = _truthy("DEMO_SEED_FORCE") and not auto

    with get_db_connection(app.config["DATABASE_PATH"]) as conn:
        conn.execute("BEGIN IMMEDIATE")
        marker = conn.execute(
            "SELECT value FROM app_settings WHERE key = 'demo_seed_v1'"
        ).fetchone()
        if marker and marker["value"] == "1" and not force:
            conn.rollback()
            return

        if force:
            conn.execute("DELETE FROM post_likes WHERE user_id IN (SELECT id FROM users WHERE username LIKE 'demo_seed_%')")
            conn.execute("DELETE FROM posts WHERE author_id IN (SELECT id FROM users WHERE username LIKE 'demo_seed_%')")
            conn.execute("DELETE FROM users WHERE username LIKE 'demo_seed_%'")
            conn.execute("DELETE FROM app_settings WHERE key = 'demo_seed_v1'")

        now = datetime.utcnow().isoformat(timespec="seconds")
        password_hash = generate_password_hash("DemoSeed123!")
        user_ids = []
        for i in range(users_count):
            username = f"demo_seed_{i:02d}"
            conn.execute(
                """
                INSERT OR IGNORE INTO users(username, password_hash, role, status, created_at, updated_at)
                VALUES (?, ?, 'user', 'active', ?, ?)
                """,
                (username, password_hash, now, now),
            )
            row = conn.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
            user_ids.append(row["id"])
            for _ in range(random.randint(2, 5)):
                content = random.choice(SNIPPETS)
                cur = conn.execute(
                    """
                    INSERT INTO posts(author_id, author_name_snapshot, author_state, content, likes, created_at, updated_at)
                    VALUES (?, ?, 'active', ?, 0, ?, ?)
                    """,
                    (row["id"], username, content, now, now),
                )
                post_id = cur.lastrowid
                for slot in range(random.randint(0, 2)):
                    conn.execute(
                        """
                        INSERT INTO post_images(post_id, position, image_blob, image_mime, image_url)
                        VALUES (?, ?, NULL, NULL, ?)
                        """,
                        (post_id, slot, f"https://picsum.photos/seed/{post_id}-{slot}/400/300"),
                    )

        posts = conn.execute("SELECT id, author_id FROM posts WHERE author_id IS NOT NULL").fetchall()
        for post in posts:
            liker_candidates = [uid for uid in user_ids if uid != post["author_id"]]
            for liker in random.sample(liker_candidates, k=random.randint(0, len(liker_candidates))):
                conn.execute(
                    "INSERT OR IGNORE INTO post_likes(post_id, user_id, created_at) VALUES (?, ?, ?)",
                    (post["id"], liker, now),
                )
        sync_post_like_counts(conn)
        conn.execute(
            "INSERT INTO app_settings(key, value) VALUES('demo_seed_v1', '1') "
            "ON CONFLICT(key) DO UPDATE SET value='1'"
        )
        conn.commit()


if __name__ == "__main__":
    from minisocial import create_app

    app = create_app()
    with app.app_context():
        run_demo_seed(app, auto=False)
