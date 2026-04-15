from __future__ import annotations

from flask import Flask

from minisocial.config import build_flask_config
from minisocial.context import register_context_processors
from minisocial.db import init_db
from minisocial.routes import admin_routes, auth_routes, feed_routes, media_routes, post_routes


def create_app() -> Flask:
    app = Flask(
        __name__,
        template_folder="../templates",
        static_folder="../static",
    )
    app.config.update(build_flask_config())

    register_context_processors(app)

    feed_routes.register_routes(app)
    auth_routes.register_routes(app)
    post_routes.register_routes(app)
    media_routes.register_routes(app)
    admin_routes.register_routes(app)

    with app.app_context():
        init_db(app)
        should_auto_seed = app.config.get("AUTO_DEMO_SEED", False)
        if app.config.get("SKIP_AUTO_DEMO_SEED", False):
            should_auto_seed = False
        if should_auto_seed:
            try:
                from seed_demo import run_demo_seed

                run_demo_seed(app, auto=True)
            except Exception as exc:
                app.logger.exception("Auto demo seed failed during app initialization.")
                raise RuntimeError(
                    "Auto demo seed failed during app initialization. "
                    "Check logs and disable MINISOCIAL_AUTO_DEMO_SEED if needed."
                ) from exc

    return app
