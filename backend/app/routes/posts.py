"""Preserve the existing public article detail contract."""
from flask import Blueprint, jsonify

from ..services.posts import get_public_post, get_public_content

posts_bp = Blueprint("posts", __name__)


@posts_bp.get("/api/content/posts/<slug>")
def get_post_by_slug(slug: str):
    post = get_public_post(slug)
    if post is None:
        response = jsonify({"error": "post not found"})
        response.status_code = 404
        response.headers["Cache-Control"] = "no-store"
    else:
        response = jsonify({"post": post})
        response.headers["Cache-Control"] = (
            "public, max-age=60, s-maxage=300, stale-while-revalidate=600"
        )
    return response


@posts_bp.get("/api/content/public")
def public_content():
    response = jsonify(get_public_content())
    response.headers["Cache-Control"] = (
        "public, max-age=60, s-maxage=300, stale-while-revalidate=600"
    )
    return response
