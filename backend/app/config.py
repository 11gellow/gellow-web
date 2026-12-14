"""Read only the settings needed by the current engineering slice."""
import os
from pathlib import Path


def load_config() -> dict[str, object]:
    # Evaluate per application creation, rather than capturing environment at import.
    default_database = str(Path(__file__).resolve().parents[1] / "instance" / "gellow.sqlite3")
    return {
        "BLOG_LOCAL": os.getenv("GELLOW_BLOG_LOCAL") == "1" and not os.getenv("VERCEL"),
        "SECRET_KEY": os.getenv("GELLOW_SECRET_KEY"),
        "AUTH_LIFETIME": 43200,
        "DB_ENGINE": os.getenv("GELLOW_DB_ENGINE", "sqlite"),
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "SESSION_COOKIE_SECURE": not (
            os.getenv("GELLOW_LOCAL_HTTP") == "1" and not os.getenv("VERCEL")
            and os.getenv("GELLOW_DB_ENGINE", "sqlite") == "sqlite"
        ),
        "SESSION_COOKIE_PATH": "/",
        "SITE_NAME": os.getenv("GELLOW_SITE_NAME", "Gellow Web").strip() or "Gellow Web",
        "FRONTEND_ROOT": str(Path(__file__).resolve().parents[2] / "gellow-homepage" / "frontend"),
        "DATABASE": os.getenv("GELLOW_DATABASE_PATH", default_database).strip() or default_database,
    }
