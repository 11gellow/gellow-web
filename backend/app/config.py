"""Read only the settings needed by the current engineering slice."""
import os


def load_config() -> dict[str, str]:
    # Evaluate per application creation, rather than capturing environment at import.
    return {"SITE_NAME": os.getenv("GELLOW_SITE_NAME", "Gellow Web").strip() or "Gellow Web"}
