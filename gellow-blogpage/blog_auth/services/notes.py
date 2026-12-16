"""Published private content only. Public content queries never reference these tables."""
from urllib.parse import unquote, urlencode

from markdown_it import MarkdownIt
from ..db import get_db
from .rbac import principal

PAGE = 20


# Both legacy and new routes enforce the same published audience, including files.
SOURCE = """ FROM private_notes n LEFT JOIN article_policy p ON p.note_id=n.id """
VISIBLE = """ WHERE n.status='published' AND (
    n.author_id=? OR p.audience='public' OR (p.audience='login' AND ? IS NOT NULL)
    OR (coalesce(p.audience,'reader')='reader' AND ?=1)
    OR (p.audience='selected' AND EXISTS (
        SELECT 1 FROM article_grants a WHERE a.note_id=n.id AND a.user_id=?))) """


def viewer():
    user = principal() or {}
    uid = user.get("id")
    return uid, uid, int("note:read" in user.get("permissions", [])), uid


def feed(page):
    return get_db().execute("""SELECT n.slug,n.title,date(n.updated_at,'unixepoch') AS updated,
        coalesce(p.category,'Note') category, coalesce(p.audience,'reader') audience"""
        + SOURCE + VISIBLE + " ORDER BY n.updated_at DESC,n.id DESC LIMIT ? OFFSET ?",
        (*viewer(), PAGE + 1, PAGE * (page - 1))).fetchall()


def attachment(slug, name):
    return get_db().execute("SELECT f.name,f.data" + SOURCE +
        " JOIN private_files f ON n.id=f.note_id " + VISIBLE + " AND n.slug=? AND f.name=?",
        (*viewer(), slug, name)).fetchone()


def file_url(slug, name):
    return "/api/auth/article-file?" + urlencode(dict(slug=slug, name=name))


def detail(slug):
    note = get_db().execute("""SELECT n.id,n.title,n.content,date(n.updated_at,'unixepoch') AS updated,
        coalesce(p.category,'Note') category, coalesce(p.audience,'reader') audience"""
        + SOURCE + VISIBLE + " AND n.slug=?", (*viewer(), slug)).fetchone()
    if not note:
        return None
    files = {f["name"]:file_url(slug, f["name"]) for f in get_db().execute(
        "SELECT name FROM private_files WHERE note_id=? ORDER BY name", (note["id"],)).fetchall()}
    md = MarkdownIt("commonmark", {"html": False}).enable("table")
    tokens = md.parse(note["content"])
    for block in tokens:
        for token in block.children or []:
            if token.type not in ("image", "link_open"):
                continue
            attr = "src" if token.type == "image" else "href"
            target = token.attrGet(attr) or ""
            if unquote(target) in files:
                token.attrSet(attr, files[unquote(target)])
            elif token.type == "image":
                token.type, token.tag = "text", ""
                token.content = "[图片未附加]"
            elif not target.startswith(("https://", "http://", "#")):
                token.attrSet(attr, "#")
    return dict(category=note["category"], audience=note["audience"], title=note["title"], updated=note["updated"], files=files,
                body=md.renderer.render(tokens, md.options, {}))
