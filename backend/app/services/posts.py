"""Public article detail rules, separate from HTTP and SQL."""
from ..repositories.posts import fetch_post_by_slug


def serialize_public_post(row) -> dict[str, object]:
    return {
        "id": row["id"],
        "slug": row["slug"],
        "title": row["title"],
        "summary": row["summary"],
        "content": row["content"],
        "status": row["status"],
        "publishedAt": row["published_at"],
        "updatedAt": row["updated_at"]
    }


def get_public_post(slug: str) -> dict[str, object] | None:
    row = fetch_post_by_slug(slug)
    if row is None:
        return None
    if row["status"] != "published":
        return None
    return serialize_public_post(row)
