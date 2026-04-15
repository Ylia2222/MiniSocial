from __future__ import annotations

from datetime import datetime

from flask import flash, redirect, render_template, request, session, url_for
from werkzeug.security import generate_password_hash

from minisocial.auth import admin_or_master_required, get_current_user, master_required
from minisocial.config import USERNAME_PATTERN
from minisocial.db import get_db_connection
from minisocial.services.feed import count_master_accounts


PLACEHOLDER_ARCHIVED = "пост от удаленного пользователя"
PLACEHOLDER_DELETED = "пост от удаленного пользователя"


def _load_users(app):
    with get_db_connection(app.config["DATABASE_PATH"]) as conn:
        return conn.execute(
            """
            SELECT id, username, role, status, created_at
            FROM users
            ORDER BY
                CASE role WHEN 'master' THEN 0 WHEN 'admin' THEN 1 ELSE 2 END,
                username COLLATE NOCASE
            """
        ).fetchall()


def _can_manage_actor(actor, target) -> bool:
    if not target:
        return False
    if actor["id"] == target["id"]:
        return False
    if target["role"] == "master":
        return False
    if actor["role"] == "admin":
        return target["role"] == "user"
    if actor["role"] == "master":
        return target["role"] in {"admin", "user"}
    return False


def register_routes(app):
    @app.get("/admin")
    @admin_or_master_required
    def admin():
        current_user = get_current_user()
        with get_db_connection(app.config["DATABASE_PATH"]) as conn:
            setting = conn.execute(
                "SELECT value FROM app_settings WHERE key = 'registration_enabled'"
            ).fetchone()
        users = _load_users(app)
        return render_template(
            "admin.html",
            users=users,
            registration_enabled=(setting and setting["value"] == "1"),
            can_manage_master_controls=(current_user and current_user["role"] == "master"),
        )

    @app.post("/admin/toggle-registration")
    @master_required
    def toggle_registration():
        action = request.form.get("action", "")
        if action not in {"on", "off"}:
            flash("Некорректная команда переключения регистрации.", "error")
            return redirect(url_for("admin"))
        value = "1" if action == "on" else "0"
        with get_db_connection(app.config["DATABASE_PATH"]) as conn:
            conn.execute(
                "INSERT INTO app_settings(key, value) VALUES('registration_enabled', ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (value,),
            )
            conn.commit()
        return redirect(url_for("admin"))

    @app.post("/admin/create-user")
    @master_required
    def create_user():
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        role = request.form.get("role", "user")
        if role not in {"user", "admin"}:
            flash("Недопустимая роль.", "error")
            return redirect(url_for("admin"))
        if not USERNAME_PATTERN.match(username):
            flash("Некорректный формат логина.", "error")
            return redirect(url_for("admin"))
        if len(password) < 8:
            flash("Пароль должен содержать минимум 8 символов.", "error")
            return redirect(url_for("admin"))
        now = datetime.utcnow().isoformat(timespec="seconds")
        try:
            with get_db_connection(app.config["DATABASE_PATH"]) as conn:
                conn.execute(
                    """
                    INSERT INTO users(username, password_hash, role, status, created_at, updated_at)
                    VALUES (?, ?, ?, 'active', ?, ?)
                    """,
                    (username, generate_password_hash(password), role, now, now),
                )
                conn.commit()
        except Exception:
            flash("Не удалось создать пользователя.", "error")
        return redirect(url_for("admin"))

    @app.post("/admin/users/<int:user_id>/archive")
    @admin_or_master_required
    def archive_user(user_id: int):
        current_user = get_current_user()
        actor = {"id": current_user["id"], "role": current_user["role"]}
        with get_db_connection(app.config["DATABASE_PATH"]) as conn:
            target = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            if not _can_manage_actor(actor, target):
                flash("Недостаточно прав для этого действия.", "error")
                return redirect(url_for("admin"))
            if target["role"] == "master" and count_master_accounts() <= 1:
                flash("Нельзя архивировать последнего master-администратора.", "error")
                return redirect(url_for("admin"))
            conn.execute("UPDATE users SET status = 'archived' WHERE id = ?", (user_id,))
            conn.execute(
                """
                UPDATE posts
                SET
                    content_backup = CASE WHEN content_backup IS NULL THEN content ELSE content_backup END,
                    content = ?,
                    author_state = 'archived'
                WHERE author_id = ?
                """,
                (PLACEHOLDER_ARCHIVED, user_id),
            )
            conn.commit()
        return redirect(url_for("admin"))

    @app.post("/admin/users/<int:user_id>/restore")
    @admin_or_master_required
    def restore_user(user_id: int):
        current_user = get_current_user()
        actor = {"id": current_user["id"], "role": current_user["role"]}
        with get_db_connection(app.config["DATABASE_PATH"]) as conn:
            target = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            if not _can_manage_actor(actor, target):
                flash("Недостаточно прав для этого действия.", "error")
                return redirect(url_for("admin"))
            conn.execute("UPDATE users SET status = 'active' WHERE id = ?", (user_id,))
            conn.execute(
                """
                UPDATE posts
                SET
                    content = COALESCE(content_backup, content),
                    content_backup = NULL,
                    author_state = 'active'
                WHERE author_id = ? AND author_state = 'archived'
                """,
                (user_id,),
            )
            conn.commit()
        return redirect(url_for("admin"))

    @app.post("/admin/users/<int:user_id>/delete")
    @admin_or_master_required
    def delete_user(user_id: int):
        current_user = get_current_user()
        if current_user["role"] != "master":
            flash("Только master может удалять пользователей навсегда.", "error")
            return redirect(url_for("admin"))
        with get_db_connection(app.config["DATABASE_PATH"]) as conn:
            target = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            if not target:
                return redirect(url_for("admin"))
            if target["id"] == current_user["id"] or target["role"] == "master":
                flash("Нельзя удалить этот аккаунт.", "error")
                return redirect(url_for("admin"))
            conn.execute(
                """
                UPDATE posts
                SET
                    author_id = NULL,
                    author_name_snapshot = 'пользователь удален',
                    content = ?,
                    content_backup = NULL,
                    author_state = 'deleted'
                WHERE author_id = ?
                """,
                (PLACEHOLDER_DELETED, user_id),
            )
            conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
            conn.commit()
        return redirect(url_for("admin"))
