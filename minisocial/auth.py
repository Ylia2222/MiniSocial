from __future__ import annotations

from functools import wraps

from flask import current_app, flash, g, redirect, session, url_for

from minisocial.db import get_db_connection


def _load_active_session_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    with get_db_connection(current_app.config["DATABASE_PATH"]) as conn:
        row = conn.execute(
            """
            SELECT id, username, role, status
            FROM users
            WHERE id = ?
            """,
            (user_id,),
        ).fetchone()
    if not row or row["status"] != "active":
        return None
    return row


def _ensure_authenticated_user():
    if not session.get("user_id"):
        flash("Сначала выполните вход.", "warning")
        return None, redirect(url_for("login"))

    row = _load_active_session_user()
    if not row:
        session.clear()
        flash("Сессия недействительна. Войдите снова.", "error")
        return None, redirect(url_for("login"))

    # Keep session role and username consistent with the database.
    session["user_id"] = row["id"]
    session["username"] = row["username"]
    session["role"] = row["role"]
    g.current_user = row
    return row, None


def get_current_user():
    user = getattr(g, "current_user", None)
    if user is not None:
        return user
    row = _load_active_session_user()
    if not row:
        return None
    session["user_id"] = row["id"]
    session["username"] = row["username"]
    session["role"] = row["role"]
    g.current_user = row
    return row


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        _, failure = _ensure_authenticated_user()
        if failure:
            return failure
        return view(*args, **kwargs)

    return wrapped


def admin_or_master_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        row, failure = _ensure_authenticated_user()
        if failure:
            return failure
        if row["role"] not in {"admin", "master"}:
            flash("Требуются права администратора.", "error")
            return redirect(url_for("feed_newest"))
        return view(*args, **kwargs)

    return wrapped


def master_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        row, failure = _ensure_authenticated_user()
        if failure:
            return failure
        if row["role"] != "master":
            flash("Требуются права master-администратора.", "error")
            return redirect(url_for("admin"))
        return view(*args, **kwargs)

    return wrapped


def current_user_can_manage_post(post) -> bool:
    user = get_current_user()
    if not user:
        return False
    return post["author_id"] == user["id"] or user["role"] in {"admin", "master"}
