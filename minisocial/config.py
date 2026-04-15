from __future__ import annotations

import os
from pathlib import Path
import re

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

IS_PRODUCTION = os.getenv("FLASK_ENV", "").strip().lower() == "production"

USERNAME_PATTERN = re.compile(r"^[a-zA-Z0-9_]{3,32}$")
MAX_POST_CONTENT_LENGTH = 280
MAX_POST_IMAGE_BYTES = 300 * 1024
MAX_IMAGES_PER_POST = 4
MAX_IMAGE_URL_LENGTH = 1024
ALLOWED_IMAGE_MIME_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
PIXEL_ART_SIZE = 8
MAX_AVATAR_BYTES = 64 * 1024
AVATAR_MIME = "image/png"
TRENDING_LIKE_WEIGHT = 3.0
TRENDING_DECAY_PER_HOUR = 0.25


TRUE_VALUES = {"1", "true", "yes", "on"}


def env_truthy(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in TRUE_VALUES


def build_flask_config() -> dict:
    secret = os.getenv("FLASK_SECRET_KEY")
    if IS_PRODUCTION and not secret:
        raise RuntimeError("FLASK_SECRET_KEY is required in production.")

    database_path = os.getenv("DATABASE_PATH") or str(PROJECT_ROOT / "minisocial.db")

    master_username = os.getenv("MASTER_ADMIN_USERNAME") or "admin"
    master_password = os.getenv("MASTER_ADMIN_PASSWORD") or "admin12345"
    if IS_PRODUCTION and (
        not os.getenv("MASTER_ADMIN_USERNAME") or not os.getenv("MASTER_ADMIN_PASSWORD")
    ):
        raise RuntimeError(
            "MASTER_ADMIN_USERNAME and MASTER_ADMIN_PASSWORD are required in production."
        )

    return {
        "SECRET_KEY": secret or "dev-only-unsafe-secret-change-in-production",
        "DATABASE_PATH": database_path,
        "REGISTRATION_ENABLED_DEFAULT": env_truthy("REGISTRATION_ENABLED_DEFAULT", True),
        "MASTER_ADMIN_USERNAME": master_username,
        "MASTER_ADMIN_PASSWORD": master_password,
        # Safety-first: demo seed is disabled unless explicitly enabled.
        "AUTO_DEMO_SEED": env_truthy("MINISOCIAL_AUTO_DEMO_SEED", False),
        # Backward compatibility for existing environments.
        "SKIP_AUTO_DEMO_SEED": env_truthy("MINISOCIAL_SKIP_AUTO_DEMO_SEED", False),
    }
