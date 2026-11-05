"""Compatibility adapter for the existing read-only scores API."""
from flask import Blueprint, jsonify, request

from ..services.scores import list_scores, parse_score_limit

scores_bp = Blueprint("scores", __name__)


@scores_bp.get("/api/scores")
def get_scores():
    try:
        limit = parse_score_limit(request.args.get("limit"))
    except ValueError:
        response = jsonify({"error": "limit must be an integer"})
        response.status_code = 400
    else:
        response = jsonify({"scores": list_scores(limit)})
    # Retain legacy body/status; other unexpected failures use the global handlers.
    response.headers["Cache-Control"] = "no-store"
    return response
