import os
import sqlite3

import httpx
import jwt
from io import BytesIO
from flask import redirect, send_file
from flask import Blueprint, current_app, g, make_response, render_template, request, session
from flask_wtf.csrf import generate_csrf, validate_csrf
from wtforms import ValidationError

from ..responses import error_response, success_response
from ..services import admin, auth, editor, notes, oauth, rbac

bp = Blueprint("auth", __name__, url_prefix="/api/auth", template_folder="../templates")


@bp.before_request
def check_request():
    if request.endpoint == 'auth.editor_page':
        g.editor_nonce = os.urandom(16).hex()
    if not current_app.secret_key or len(current_app.secret_key.strip()) < 32:
        return error_response("unavailable", "认证服务尚未配置", 503)
    if request.method == "POST":
        if request.endpoint in ("auth.assign_role", "auth.set_status") and not session.get("sid"):
            return error_response("unauthenticated", "请先登录", 401)
        if request.headers.get("Sec-Fetch-Site") == "cross-site":
            return error_response("csrf", "请从本站操作", 403)
        request.max_content_length = 4194304 if request.endpoint == "auth.save_article" else 8192
        token = request.headers.get("X-CSRF-Token", "")
        try:
            if not token.isascii():
                raise ValidationError()
            validate_csrf(token)
        except ValidationError:
            return error_response("csrf", "页面已过期，请刷新后重试", 403)
        if not request.is_json:
            return error_response("invalid_type", "请提交 JSON", 415)
        if request.endpoint in ("auth.login", "auth.register", "auth.oauth_start"):
            limit = 10 if request.endpoint != "auth.register" else 5
            address = request.remote_addr or "unknown"
            if os.getenv("VERCEL") == "1":
                address = request.headers.get("X-Vercel-Forwarded-For", address).split(",")[0].strip()
            if not auth.allowed(request.endpoint, address, limit):
                return error_response("rate_limit", "尝试过多，请稍后再试", 429)


def fields(*names):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValueError("请求格式不正确")
    if any(key in data for key in ("role", "roles", "permissions", "admin", "is_admin")):
        raise ValueError("账号请求不能指定角色")
    for name in names:
        value = data.get(name)
        if not isinstance(value, str) or not value or len(value) > 320 or not value.isprintable():
            raise ValueError("请检查输入内容")
    if len(data["password"]) > 128:
        raise ValueError("密码过长")
    return [data[name] for name in names]


@bp.get("/csrf")
def csrf():
    return success_response({"csrfToken": generate_csrf(), "providers": oauth.available()})


@bp.post("/oauth")
def oauth_start():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or data.get("provider") not in oauth.available():
        return error_response("unavailable", "该登录方式尚未配置", 400)
    sid = session.get("sid", "")
    if sid and not auth.current_user(sid):
        session.pop("sid")
        sid = ""
    if data.get("intent") != ("bind" if sid else "login"):
        return error_response("expired", "登录状态已变化，请刷新后重试", 409)
    browser, url = oauth.start(data["provider"], sid)
    session["oauth_browser"] = browser
    return success_response({"url": url})


def account_result(result):
    response = redirect("/account?oauth=" + result, 303)
    response.headers.update({"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})
    return response


@bp.get("/github-callback", defaults={"provider": "github"})
@bp.get("/google-callback", defaults={"provider": "google"})
def oauth_callback(provider):
    browser = session.get("oauth_browser")
    sid = session.get("sid", "")
    state = request.args.getlist("state")
    if not browser or provider not in oauth.available() or len(state) != 1:
        return account_result("expired")
    flow = oauth.consume(provider, state[0], browser, sid)
    if not flow:
        return account_result("expired")
    session.pop("oauth_browser")
    if "error" in request.args:
        return account_result("cancelled")
    codes = request.args.getlist("code")
    if len(codes) != 1 or not codes[0] or len(codes[0]) > 4096:
        return account_result("failed")
    try:
        subject, email = oauth.exchange(provider, flow, codes[0])
        token = oauth.finish(provider, subject, email, sid)
    except (oauth.Conflict, sqlite3.IntegrityError):
        return account_result("conflict")
    except (ValueError, TypeError, KeyError, AttributeError, StopIteration,
            httpx.HTTPError, jwt.PyJWTError):
        return account_result("failed")
    session.clear()
    session["sid"] = token
    return account_result("bound" if sid else "success")


@bp.post("/register")
def register():
    try:
        row = auth.register(*fields("username", "email", "password"))
    except ValueError as exc:
        return error_response("invalid_input", str(exc), 400)
    if not row:
        return error_response("duplicate", "用户名或邮箱已被使用", 409)
    return success_response({"user": auth.public_user(row)}, 201)


@bp.post("/login")
def login():
    try:
        result = auth.login(*fields("identifier", "password"), session.get("sid", ""),
                            current_app.config["AUTH_LIFETIME"])
    except ValueError:
        result = None
    if not result:
        return error_response("invalid_credentials", "账号或密码错误，或账号不可用", 401)
    session.clear()
    session["sid"], user = result
    return success_response({"user": user, "csrfToken": generate_csrf()})


@bp.get("/me")
@rbac.login_required
def me():
    user = g.blog_user
    return success_response({
        "user": auth.public_user(user),
        "linked": oauth.linked(user["id"]) if oauth.available() else [],
        "roles": user["roles"],
        "permissions": user["permissions"],
    })


@bp.post("/username")
@rbac.login_required
def change_username():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or set(data) != {"username"} or not isinstance(data["username"], str):
        return error_response("invalid_input", "请填写新用户名", 400)
    try:
        row = auth.rename(g.blog_user["id"], session["sid"], data["username"])
    except ValueError as exc:
        return error_response("invalid_input", str(exc), 400)
    except sqlite3.IntegrityError:
        return error_response("duplicate", "这个用户名已被使用，请换一个", 409)
    if not row:
        return error_response("unauthenticated", "登录已过期，请重新登录", 401)
    return success_response({"user": auth.public_user(row)})


@bp.get("/access")
def access():
    user = rbac.principal()
    if not user:
        return success_response({"roles": ["guest"], "permissions": []})
    return success_response({"roles": user["roles"], "permissions": user["permissions"]})


@bp.get("/note-access")
@rbac.permission_required("note:read")
def note_access():
    return success_response({"allowed": True})


@bp.get("/roles")
@rbac.permission_required("user:read")
def roles():
    user_id = request.args.get("user_id", type=int)
    if user_id is None or not 0 < user_id < 2**63:
        return error_response("invalid_input", "用户编号无效", 400)
    result = rbac.access_for(user_id)
    if result is None:
        return error_response("not_found", "找不到用户", 404)
    return success_response({"user_id": user_id, **result})


@bp.post("/roles")
@rbac.permission_required("role:assign")
def assign_role():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or set(data) != {"user_id", "role", "action"}:
        return error_response("invalid_input", "请指定用户编号、角色与操作", 400)
    target, role, action = data["user_id"], data["role"], data["action"]
    if type(target) is not int or not 0 < target < 2**63:
        return error_response("invalid_input", "用户编号无效", 400)
    if target == g.blog_user["id"]:
        return error_response("forbidden", "不能修改自己的角色", 403)
    if role not in rbac.ASSIGNABLE or action not in ("grant", "revoke"):
        return error_response("invalid_input", "角色或操作无效", 400)
    if rbac.access_for(target) is None:
        return error_response("not_found", "找不到用户", 404)
    changed = rbac.change_role(target, role, action)
    if not changed:
        return error_response("conflict", "角色未变更，请核对账号和当前角色", 409)
    return success_response({"user_id": target, "role": role, "action": action})


@bp.after_request
def protect_notes(response):
    if request.path.startswith(("/api/auth/note","/api/auth/article","/api/auth/editor")):
        response.headers.update({
            "Cache-Control": "private, no-store",
            "Vary": "Cookie",
            "Referrer-Policy": "no-referrer",
            "X-Robots-Tag": "noindex, nofollow, noarchive",
            "X-Content-Type-Options": "nosniff",
            "Cross-Origin-Resource-Policy": "same-origin",
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; "
                                       "img-src 'self'; frame-ancestors 'none'; base-uri 'none'",
        })
        if request.endpoint == "auth.editor_page":
            response.headers["Content-Security-Policy"] += (
                "; connect-src 'self'; script-src 'nonce-" + g.editor_nonce + "'")
    return response


@bp.get("/editor")
@rbac.permission_required("user:manage")
def editor_page():
    uid = g.blog_user["id"]
    article = editor.load(uid, request.args["slug"]) if "slug" in request.args else None
    if "slug" in request.args and not article:
        return error_response("not_found","未找到文章",404)
    return render_template("editor.html", article=article, articles=editor.library(uid),
                           scopes=editor.AUDIENCES, csrf=generate_csrf(), nonce=g.editor_nonce)


@bp.post("/article-save")
@rbac.permission_required("user:manage")
def save_article():
    data = request.get_json(silent=True)
    try:
        editor.save(g.blog_user["id"],data)
    except (ValueError,TypeError,KeyError,AttributeError):
        return error_response("invalid","请检查标题、地址、授权用户和附件大小",400)
    except (editor.Conflict, sqlite3.IntegrityError):
        return error_response("conflict","地址或附件重名，或文章已更新，请刷新核对",409)
    except PermissionError:
        return error_response("forbidden","没有编辑权限",403)
    return success_response({"slug":data["slug"]})


@bp.get("/articles")
def articles():
    return show_feed()


@bp.get("/article")
def article():
    return show_detail()


@bp.get("/article-file")
def article_file():
    return show_file()


@bp.get("/notes")
@rbac.permission_required("note:read")
def private_feed():
    return show_feed()


def show_feed():
    page = request.args.get("page", "1")
    if not page.isascii() or not page.isdecimal() or len(page) > 7 or int(page) < 1:
        return error_response("invalid_input", "页码无效", 400)
    rows = notes.feed(int(page))
    return render_template("private_notes.html", scopes=editor.AUDIENCES, rows=rows[:notes.PAGE], page=int(page),
                           more=len(rows)>notes.PAGE)


@bp.get("/note")
@rbac.permission_required("note:read")
def private_detail():
    return show_detail()


def show_detail():
    note = notes.detail(request.args.get("slug", ""))
    if not note:
        return error_response("not_found", "笔记不存在", 404)
    return render_template("private_notes.html", scopes=editor.AUDIENCES, note=note)


@bp.get("/note-file")
@rbac.permission_required("note:read")
def private_file():
    return show_file()


def show_file():
    row = notes.attachment(request.args.get("slug", ""), request.args.get("name", ""))
    if not row:
        return error_response("not_found", "附件不存在", 404)
    data = row["data"]
    mime = "application/octet-stream"
    if data.startswith(bytes.fromhex("89504e470d0a1a0a")):
        mime = "image/png"
    elif data.startswith(bytes.fromhex("ffd8ff")):
        mime = "image/jpeg"
    elif data.startswith((b"GIF89a", b"GIF87a")):
        mime = "image/gif"
    return send_file(BytesIO(data), mimetype=mime, download_name=row["name"],
                     as_attachment=not mime.startswith("image/"), conditional=False, etag=False)


@bp.get("/admin")
@rbac.permission_required("user:read")
def dashboard():
    response = make_response(render_template("blog_admin.html", actor=g.blog_user,
                                             csrf_token=generate_csrf()))
    response.headers.update({
        "Cache-Control": "private, no-store",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
        "Content-Security-Policy": "frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
    })
    return response


@bp.get("/users")
@rbac.permission_required("user:read")
def users():
    term = request.args.get("q", "").strip()
    page = request.args.get("page", "1")
    if len(term) > 128 or (term and not term.isprintable()):
        return error_response("invalid_input", "搜索词过长或格式不正确", 400)
    if not page.isascii() or not page.isdecimal() or len(page) > 7 or int(page) < 1:
        return error_response("invalid_input", "页码无效", 400)
    return success_response(admin.users(term, int(page)))


@bp.get("/user")
@rbac.permission_required("user:read")
def user_detail():
    target = request.args.get("user_id", type=int)
    if target is None or not 0 < target < 2**63:
        return error_response("invalid_input", "用户编号无效", 400)
    user = admin.detail(target)
    if user is None:
        return error_response("not_found", "找不到用户", 404)
    return success_response({"user": user})


@bp.post("/status")
@rbac.permission_required("user:manage")
def set_status():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or set(data) != {"user_id", "enabled"}:
        return error_response("invalid_input", "请指定账号与状态", 400)
    target, enabled = data["user_id"], data["enabled"]
    if type(target) is not int or not 0 < target < 2**63 or type(enabled) is not bool:
        return error_response("invalid_input", "账号或状态无效", 400)
    if target == g.blog_user["id"]:
        return error_response("forbidden", "不能修改自己的账号状态", 403)
    if not admin.set_enabled(target, enabled):
        if not admin.exists(target):
            return error_response("not_found", "找不到用户", 404)
        return error_response("conflict", "状态未变更，请刷新后重试", 409)
    return success_response({"user_id": target, "enabled": enabled})


@bp.post("/logout")
def logout():
    if "sid" in session:
        auth.logout(session["sid"])
    session.clear()
    return success_response({"csrfToken": generate_csrf()})
