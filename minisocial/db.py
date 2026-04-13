from __future__ import annotations

import sqlite3
import struct
from datetime import datetime

from werkzeug.security import generate_password_hash

from minisocial.config import AVATAR_MIME


def get_db_connection(database_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(database_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def validate_png_dimensions(data: bytes, width: int, height: int) -> bool:
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
        return False
    if data[12:16] != b"IHDR":
        return False
    w, h = struct.unpack(">II", data[16:24])
    return w == width and h == height


def sync_post_like_counts(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        UPDATE posts
        SET likes = (
            SELECT COUNT(*) FROM post_likes pl WHERE pl.post_id = posts.id
        )
        """
    )


def ensure_registration_setting(conn: sqlite3.Connection, default_value: bool) -> None:
    row = conn.execute(
        "SELECT value FROM app_settings WHERE key = 'registration_enabled'"
    ).fetchone()
    if row is None:
        conn.execute(
            "INSERT INTO app_settings(key, value) VALUES('registration_enabled', ?)",
            ("1" if default_value else "0",),
        )


def count_master_accounts(conn: sqlite3.Connection) -> int:
    row = conn.execute(
        "SELECT COUNT(*) AS count FROM users WHERE role = 'master'"
    ).fetchone()
    return int(row["count"]) if row else 0


def ensure_master_account(conn: sqlite3.Connection, username: str, password: str) -> None:
    conn.execute("UPDATE users SET role = 'master' WHERE role = 'master_admin'")
    if count_master_accounts(conn) > 0:
        return
    now = datetime.utcnow().isoformat(timespec="seconds")
    conn.execute(
        """
        INSERT INTO users(
            username, password_hash, role, status, created_at, updated_at, avatar_blob, avatar_mime
        ) VALUES (?, ?, 'master', 'active', ?, ?, NULL, ?)
        """,
        (username, generate_password_hash(password), now, now, AVATAR_MIME),
    )


def migrate_legacy_post_images(conn: sqlite3.Connection) -> None:
    legacy_rows = conn.execute(
        """
        SELECT id, image_blob, image_mime, image_url
        FROM posts
        WHERE (image_blob IS NOT NULL OR image_url IS NOT NULL)
        """
    ).fetchall()
    for row in legacy_rows:
        existing = conn.execute(
            "SELECT 1 FROM post_images WHERE post_id = ? AND position = 0",
            (row["id"],),
        ).fetchone()
        if existing is None:
            conn.execute(
                """
                INSERT INTO post_images(post_id, position, image_blob, image_mime, image_url)
                VALUES (?, 0, ?, ?, ?)
                """,
                (row["id"], row["image_blob"], row["image_mime"], row["image_url"]),
            )


def ensure_column(conn: sqlite3.Connection, table: str, column: str, ddl: str) -> None:
    existing = {
        row["name"]
        for row in conn.execute(f"PRAGMA table_info({table})").fetchall()
    }
    if column not in existing:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {ddl}")


def init_db(app) -> None:
    with get_db_connection(app.config["DATABASE_PATH"]) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'user',
                status TEXT NOT NULL DEFAULT 'active',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                avatar_blob BLOB,
                avatar_mime TEXT
            );

            CREATE TABLE IF NOT EXISTS posts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                author_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                author_name_snapshot TEXT,
                author_state TEXT NOT NULL DEFAULT 'active',
                content TEXT NOT NULL,
                content_backup TEXT,
                likes INTEGER NOT NULL DEFAULT 0,
                image_blob BLOB,
                image_mime TEXT,
                image_url TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS post_likes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                post_id INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                created_at TEXT NOT NULL,
                UNIQUE(post_id, user_id)
            );

            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS post_images (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                post_id INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
                position INTEGER NOT NULL,
                image_blob BLOB,
                image_mime TEXT,
                image_url TEXT,
                UNIQUE(post_id, position)
            );
            """
        )

        ensure_column(conn, "users", "avatar_blob", "avatar_blob BLOB")
        ensure_column(conn, "users", "avatar_mime", "avatar_mime TEXT")
        ensure_column(conn, "posts", "author_id", "author_id INTEGER REFERENCES users(id) ON DELETE SET NULL")
        ensure_column(conn, "posts", "author_name_snapshot", "author_name_snapshot TEXT")
        ensure_column(conn, "posts", "author_state", "author_state TEXT NOT NULL DEFAULT 'active'")
        ensure_column(conn, "posts", "content_backup", "content_backup TEXT")

        ensure_registration_setting(conn, app.config["REGISTRATION_ENABLED_DEFAULT"])
        ensure_master_account(
            conn,
            app.config["MASTER_ADMIN_USERNAME"],
            app.config["MASTER_ADMIN_PASSWORD"],
        )
        migrate_legacy_post_images(conn)
        sync_post_like_counts(conn)
        conn.commit()
