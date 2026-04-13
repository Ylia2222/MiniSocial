from __future__ import annotations

from functools import wraps

from flask import flash, redirect, session, url_for


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Сначала выполните вход.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped


def admin_or_master_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if session.get("role") not in {"admin", "master"}:
            flash("Требуются права администратора.", "error")
            return redirect(url_for("feed_newest"))
        return view(*args, **kwargs)

    return wrapped


def master_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if session.get("role") != "master":
            flash("Требуются права master-администратора.", "error")
            return redirect(url_for("admin"))
        return view(*args, **kwargs)

    return wrapped


def current_user_can_manage_post(post) -> bool:
    user_id = session.get("user_id")
    role = session.get("role")
    if not user_id:
        return False
    return post["author_id"] == user_id or role in {"admin", "master"}
