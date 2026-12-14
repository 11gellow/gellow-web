"""Blog-only endpoint. No Warp routes or automatic database initialization."""
import os

from flask import Flask
from . import db, responses
from .routes.auth import bp


def create_blog_app(config=None):
    app = Flask(__name__, static_folder=None)
    app.config.update(
        SECRET_KEY=os.getenv("GELLOW_SECRET_KEY"),
        SESSION_COOKIE_NAME="gellow_blog",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SECURE=True,
        SESSION_COOKIE_SAMESITE="Lax",
        AUTH_LIFETIME=43200,
        DB_ENGINE="turso",
    )
    if config:
        app.config.update(config)
    db.init_app(app)
    responses.init_app(app)
    app.register_blueprint(bp)
    return app
