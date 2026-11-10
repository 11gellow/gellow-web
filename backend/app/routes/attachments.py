"""Binary responses for the existing public attachment contract."""
from io import BytesIO

from flask import Blueprint, jsonify, send_file

from ..services.attachments import get_public_attachment, is_inline_attachment

attachments_bp = Blueprint("attachments", __name__)


@attachments_bp.get("/api/attachments/<int:attachment_id>/<path:_filename>")
def get_attachment(attachment_id: int, _filename: str):
    attachment = get_public_attachment(attachment_id)
    if attachment is None:
        response = jsonify({"error":"attachment not found"})
        response.status_code = 404
        response.headers["Cache-Control"] = "no-store"
        return response
    filename = attachment["filename"]
    mime_type = attachment["mime_type"]
    return send_file(
        BytesIO(attachment["file_blob"]),
        mimetype=mime_type,
        download_name=filename,
        as_attachment=not is_inline_attachment(mime_type, filename),
        max_age=86400,
    )
