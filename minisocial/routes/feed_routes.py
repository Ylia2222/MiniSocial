from __future__ import annotations

from flask import redirect, render_template, url_for

from minisocial.services.feed import fetch_posts


def register_routes(app):
    @app.get("/")
    def root():
        return redirect(url_for("feed_newest"))

    @app.get("/feed/newest")
    def feed_newest():
        return render_template("index.html", posts=fetch_posts("newest"), feed_type="newest")

    @app.get("/feed/trending")
    def feed_trending():
        return render_template(
            "index.html", posts=fetch_posts("trending"), feed_type="trending"
        )
