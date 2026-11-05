"""Compatibility adapter for the existing scores API."""
from flask import Blueprint, jsonify, request

from ..services.scores import list_scores, parse_score_limit, submit_score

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


@scores_bp.post("/api/scores")
def create_score():
    try:
        score = submit_score(request.get_json(silent=True))
    except ValueError as error:
        response = jsonify({"error": str(error)})
        response.status_code = 400
    else:
        response = jsonify({"score": score})
        response.status_code = 201
    response.headers["Cache-Control"] = "no-store"
    return response
