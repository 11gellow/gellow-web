"""Read only the settings needed by the current engineering slice."""
import os
from pathlib import Path


def load_config() -> dict[str, str | bool]:
    # Evaluate per application creation, rather than capturing environment at import.
    default_database = str(Path(__file__).resolve().parents[1] / "instance" / "gellow.sqlite3")
    return {
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "SESSION_COOKIE_SECURE": True,
        "SESSION_COOKIE_PATH": "/",
        "SITE_NAME": os.getenv("GELLOW_SITE_NAME", "Gellow Web").strip() or "Gellow Web",
        "FRONTEND_ROOT": str(Path(__file__).resolve().parents[2] / "gellow-homepage" / "frontend"),
        "DATABASE": os.getenv("GELLOW_DATABASE_PATH", default_database).strip() or default_database,
    }
