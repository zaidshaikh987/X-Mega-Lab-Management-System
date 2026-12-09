"""Development and local test settings."""

from .base import *  # noqa: F403
from .base import BASE_DIR, env

DEBUG = env.bool("DEBUG", default=True)
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=["127.0.0.1", "localhost", "testserver"])

_use_sqlite = env("DB_ENGINE", default="") == "sqlite" or (
    not (BASE_DIR / ".env").exists() and not env("DB_PASSWORD", default="")
)
if _use_sqlite:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
            "OPTIONS": {"timeout": 20},
        }
    }

EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
