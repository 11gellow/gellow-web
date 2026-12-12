"""Serve the existing homepage assets without turning unknown APIs into HTML."""
from pathlib import Path

from flask import Blueprint, abort, current_app, make_response, render_template, send_from_directory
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


@frontend_bp.get("/account")
def account():
    response = make_response(render_template("account.html"))
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Frame-Options"] = "DENY"
    return response


@frontend_bp.get("/")
@frontend_bp.get("/<path:path>")
def serve_frontend(path: str = ""):
    root, asset_exists = _frontend_target(path)
    filename = choose_frontend_file(path, asset_exists)
    if not filename:
        abort(404)
    if filename == "index.html" and current_app.secret_key:
        index = (Path(root) / filename).resolve()
        if not index.is_relative_to(Path(root)) or not index.is_file():
            abort(404)
        html = index.read_text(encoding="utf8")
        link = ('<a href="/account" style="position:fixed;right:18px;bottom:18px;z-index:4;'
                'background:#161d35;color:#ffcf70;padding:9px 16px;border:2px solid currentColor;'
                'text-decoration:none">账号中心</a>')
        response = make_response(html.replace("</body>", link + "</body>", 1))
        response.headers["Cache-Control"] = "no-store"
        return response
    return send_from_directory(root, filename)
