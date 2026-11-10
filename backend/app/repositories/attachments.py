"""Read legacy public attachments without schema initialization."""
from ..db import get_db


def fetch_attachment_row(attachment_id: int):
    return get_db().execute(
        "SELECT filename, mime_type, file_blob FROM attachments WHERE id = ?",
        (attachment_id,),
    ).fetchone()
