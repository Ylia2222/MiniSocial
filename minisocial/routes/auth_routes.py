from __future__ import annotations

from datetime import datetime

from flask import flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from minisocial.auth import login_required
from minisocial.config import USERNAME_PATTERN
from minisocial.db import get_db_connection


def is_registration_enabled(app):
    with get_db_connection(app.config["DATABASE_PATH"]) as conn:
        row = conn.execute(
            "SELECT value FROM app_settings WHERE key = 'registration_enabled'"
        ).fetchone()
        return (row and row["value"] == "1") or (row is None)


def register_routes(app):
    @app.route("/register", methods=["GET", "POST"])
    def register():
        if request.method == "GET":
            return render_template("register.html", registration_enabled=is_registration_enabled(app))

        if not is_registration_enabled(app):
            flash("Регистрация сейчас отключена.", "error")
            return redirect(url_for("login"))

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if not USERNAME_PATTERN.match(username):
            flash("Логин: 3-32 символа, только буквы, цифры или подчёркивание.", "error")
            return redirect(url_for("register"))
        if len(password) < 8:
            flash("Пароль должен содержать минимум 8 символов.", "error")
            return redirect(url_for("register"))

        now = datetime.utcnow().isoformat(timespec="seconds")
        try:
            with get_db_connection(app.config["DATABASE_PATH"]) as conn:
                conn.execute(
                    """
                    INSERT INTO users(username, password_hash, role, status, created_at, updated_at)
                    VALUES(?, ?, 'user', 'active', ?, ?)
                    """,
                    (username, generate_password_hash(password), now, now),
                )
                conn.commit()
        except Exception:
            flash("Не удалось зарегистрироваться. Возможно, логин уже занят.", "error")
            return redirect(url_for("register"))
        flash("Аккаунт создан. Теперь войдите в систему.", "success")
        return redirect(url_for("login"))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "GET":
            return render_template("login.html")

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        with get_db_connection(app.config["DATABASE_PATH"]) as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE username = ?",
                (username,),
            ).fetchone()
        if not row or not check_password_hash(row["password_hash"], password):
            flash("Неверный логин или пароль.", "error")
            return redirect(url_for("login"))
        if row["status"] != "active":
            session.clear()
            flash("Этот аккаунт архивирован.", "error")
            return redirect(url_for("login"))

        session["user_id"] = row["id"]
        session["username"] = row["username"]
        session["role"] = row["role"]
        return redirect(url_for("feed_newest"))

    @app.post("/logout")
    @login_required
    def logout():
        session.clear()
        return redirect(url_for("login"))
