"""Legacy scoreboard input and output contracts."""
from ..repositories.scores import fetch_score_rows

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
