"""Read existing post rows without initializing tables."""
from ..db import get_db


def fetch_post_by_slug(slug: str):
    return get_db().execute(
        """
        SELECT id, slug, title, summary, content, status, published_at, updated_at
        FROM blog_posts WHERE slug = ?
        """,
        (slug,),
    ).fetchone()


def fetch_published_posts():
    return get_db().execute(
        """
        SELECT id, slug, title, summary, content, status, published_at, updated_at
        FROM blog_posts WHERE status = 'published'
        ORDER BY datetime(published_at) DESC, datetime(updated_at) DESC, id DESC
        """
    ).fetchall()


def fetch_setting_rows():
    return get_db().execute(
        "SELECT setting_key, setting_value FROM site_settings"
    ).fetchall()
