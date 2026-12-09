"""Logging configuration for console and rotating file handlers."""

from pathlib import Path


def _rotating_file_handler(log_path: Path, level: str, backups: int) -> dict:
    """Build rotating file handler dictionary for a given log path and level."""
    return {
        "class": "logging.handlers.RotatingFileHandler",
        "filename": str(log_path),
        "maxBytes": 5 * 1024 * 1024,
        "backupCount": backups,
        "level": level,
        "formatter": "structured",
        "encoding": "utf-8",
    }


def build_logging_config(base_dir: Path) -> dict:
    """Return Django LOGGING dictionary with rotating app and error files."""
    log_dir = base_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    return {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "structured": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"},
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "level": "INFO",
                "formatter": "structured",
            },
            "app_file": _rotating_file_handler(log_dir / "app.log", "INFO", 3),
            "error_file": _rotating_file_handler(log_dir / "error.log", "ERROR", 5),
        },
        "root": {"handlers": ["console", "app_file", "error_file"], "level": "INFO"},
        "loggers": {
            "django.request": {
                "handlers": ["console", "error_file"],
                "level": "ERROR",
                "propagate": False,
            },
        },
    }
