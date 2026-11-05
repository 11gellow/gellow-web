"""Read the existing scores schema; initialization is a separate task."""
from ..db import get_db


def fetch_score_rows(limit: int):
    return get_db().execute(
        """
        SELECT id, username, score, created_at
        FROM scores
        ORDER BY score DESC, datetime(created_at) DESC, id DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
