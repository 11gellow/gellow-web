"""Serve the existing homepage assets without turning unknown APIs into HTML."""
from pathlib import Path

from flask import Blueprint, abort, current_app, send_from_directory
from werkzeug.security import safe_join

from ..services.frontend import choose_frontend_file

frontend_bp = Blueprint("frontend", __name__)


def _frontend_target(path: str) -> tuple[str, bool]:
    # Keep path validation and API boundaries outside the learner's TODO.
    if path == "api" or path.startswith("api/"):
        abort(404)
    root = Path(current_app.config["FRONTEND_ROOT"]).resolve()
    joined = safe_join(str(root), path)
    if joined is None:
        abort(404)
    candidate = Path(joined).resolve()
    if not candidate.is_relative_to(root):
        abort(404)
    return str(root), candidate.is_file()


@frontend_bp.get("/")
@frontend_bp.get("/<path:path>")
def serve_frontend(path: str = ""):
    root, asset_exists = _frontend_target(path)
    filename = choose_frontend_file(path, asset_exists)
    if not filename:
        abort(404)
    else:
        return send_from_directory(root, filename)
