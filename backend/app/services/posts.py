"""Public article detail rules, separate from HTTP and SQL."""
import json

from ..repositories.posts import fetch_post_by_slug, fetch_published_posts, fetch_setting_rows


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


def parse_setting_value(raw_value: str):
    try:
        value = json.loads(raw_value)
        return value
    except json.JSONDecodeError:
        return raw_value


def build_settings_map(rows) -> dict[str, object]:
    results = {}
    for row in rows:
        key = row["setting_key"]
        value = parse_setting_value(row["setting_value"])
        results[key] = value
    return results


def get_public_content() -> dict[str, object]:
    rows = fetch_published_posts()
    posts = []
    for row in rows:
        data1 = serialize_public_post(row)
        posts.append(data1)
    settings = fetch_setting_rows()
    settings = build_settings_map(settings)
    return {"posts": posts, "settings": settings}
