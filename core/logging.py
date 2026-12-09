"""Logging configuration for console and rotating file handlers."""

from pathlib import Path


def build_logging_config(base_dir: Path) -> dict:
    """Return Django LOGGING dictionary with rotating app and error files."""
    log_dir = base_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    return {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "structured": {
                "format": "%(asctime)s %(levelname)s %(name)s %(message)s",
            },
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "level": "INFO",
                "formatter": "structured",
            },
            "app_file": {
                "class": "logging.handlers.RotatingFileHandler",
                "filename": str(log_dir / "app.log"),
                "maxBytes": 5 * 1024 * 1024,
                "backupCount": 3,
                "level": "INFO",
                "formatter": "structured",
                "encoding": "utf-8",
            },
            "error_file": {
                "class": "logging.handlers.RotatingFileHandler",
                "filename": str(log_dir / "error.log"),
                "maxBytes": 5 * 1024 * 1024,
                "backupCount": 5,
                "level": "ERROR",
                "formatter": "structured",
                "encoding": "utf-8",
            },
        },
        "root": {
            "handlers": ["console", "app_file", "error_file"],
            "level": "INFO",
        },
        "loggers": {
            "django.request": {
                "handlers": ["console", "error_file"],
                "level": "ERROR",
                "propagate": False,
            },
        },
    }
