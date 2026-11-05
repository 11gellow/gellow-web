"""Legacy scoreboard input and output contracts."""
from ..db import transaction
from ..repositories.scores import fetch_score_rows, insert_score_row

DEFAULT_SCORE_LIMIT = 12
MAX_SCORE_LIMIT = 100


def parse_score_limit(raw_limit: str | None) -> int:
    if raw_limit is None:
        return 12

    try:
        limit = int(raw_limit)
    except ValueError:
        raise ValueError("limit must be an integer")
    if limit < 1:
        limit = 1
    elif limit > 100:
        limit = 100
    return limit


def serialize_score(row) -> dict[str, object]:
    return {
        "id": row["id"],
        "name": row["username"],
        "score": row["score"],
        "createdAt": row["created_at"]
    }


def list_scores(limit: int) -> list[dict[str, object]]:
    rows = fetch_score_rows(limit)
    score_rows = []

    for row in rows:
        temp = serialize_score(row)
        score_rows.append(temp)
    return score_rows


def normalize_score_name(raw_name) -> str:
    name = str(raw_name).strip()
    if not name:
        raise ValueError("name is required")

    if len(name) > 16:
        raise ValueError("name must be 16 characters or fewer")
    return name


def parse_score_value(raw_score) -> int:
    try:
        score = int(raw_score)
    except (ValueError, TypeError):
        raise ValueError("score must be an integer")
    if score < 0:
        raise ValueError("score must be non-negative")
    return score


def submit_score(payload) -> dict[str, object]:
    if not isinstance(payload, dict):
        raise ValueError("request body must be JSON")
    username = normalize_score_name(payload.get("name", ""))
    score = parse_score_value(payload.get("score"))
    with transaction() as connection:
        row = insert_score_row(connection, username, score)
        result = serialize_score(row)
    return result
