"""Application factory for the new, independently testable backend."""
from collections.abc import Mapping

from flask import Flask

from . import db, responses, schema_cli
from .config import load_config
from .routes.auth import bp as auth_bp
from .routes.health import health_bp
from .routes.scores import scores_bp
from .routes.posts import posts_bp
from .routes.attachments import attachments_bp
from .routes.frontend import frontend_bp


def create_app(config: Mapping[str, object] | None = None) -> Flask:
    app = Flask(__name__, static_folder=None)
    app.config.from_mapping(load_config())
    if config is not None:
        app.config.from_mapping(config)
    if app.config.get("BLOG_AUTH") or (app.config.get("DB_ENGINE") == "sqlite" and app.config.get("BLOG_LOCAL")):
        app.register_blueprint(auth_bp)
    db.init_app(app)
    responses.init_app(app)
    schema_cli.init_app(app)
    app.register_blueprint(health_bp)
    app.register_blueprint(scores_bp)
    app.register_blueprint(posts_bp)
    app.register_blueprint(attachments_bp)
    app.register_blueprint(frontend_bp)
    return app
