"""Legacy public file classification and lookup rules."""
from pathlib import Path

from ..repositories.attachments import fetch_attachment_row

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".avif"}
VIDEO_SUFFIXES = {".mp4", ".webm", ".ogg", ".mov", ".m4v"}
AUDIO_SUFFIXES = {".mp3", ".wav", ".flac", ".aac", ".m4a", ".ogg"}
OFFICE_SUFFIXES = {".doc", ".docx", ".ppt", ".pptx", ".xls", ".xlsx"}


def classify_attachment(mime_type: str, filename: str) -> str:
    mime = mime_type.lower()
    suffix = Path(filename).suffix.lower()
    if mime.startswith("image/") or suffix in IMAGE_SUFFIXES:
        return "image"
    if mime.startswith("video/") or suffix in VIDEO_SUFFIXES:
        return "video"
    if mime.startswith("audio/") or suffix in AUDIO_SUFFIXES:
        return "audio"
    if mime == "application/pdf" or suffix == ".pdf":
        return "pdf"
    if suffix in OFFICE_SUFFIXES:
        return "office"

    return "file"


def is_inline_attachment(mime_type: str, filename: str) -> bool:
    kind = classify_attachment(mime_type, filename)
    return kind in {"image", "video", "audio"} or mime_type.startswith("text/")
def get_public_attachment(attachment_id: int) -> dict[str, object] | None:
    row = fetch_attachment_row(attachment_id)
    if not row:
        return None
    return {
        "filename": row["filename"],
        "mime_type": row["mime_type"],
        "file_blob": row["file_blob"]
    }
