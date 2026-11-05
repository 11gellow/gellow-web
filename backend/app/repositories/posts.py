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
