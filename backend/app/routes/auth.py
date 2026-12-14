import os
from flask import Blueprint, current_app, request, session
from flask_wtf.csrf import generate_csrf, validate_csrf
from wtforms import ValidationError

from ..responses import error_response, success_response
from ..services import auth

bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@bp.before_request
def check_request():
    if not current_app.secret_key or len(current_app.secret_key.strip()) < 32:
        return error_response("unavailable", "认证服务尚未配置", 503)
    if request.method == "POST":
        if request.headers.get("Sec-Fetch-Site") == "cross-site":
            return error_response("csrf", "请从本站操作", 403)
        request.max_content_length = 8192
        token = request.headers.get("X-CSRF-Token", "")
        try:
            if not token.isascii():
                raise ValidationError()
            validate_csrf(token)
        except ValidationError:
            return error_response("csrf", "页面已过期，请刷新后重试", 403)
        if not request.is_json:
            return error_response("invalid_type", "请提交 JSON", 415)
        if request.endpoint in ("auth.login", "auth.register"):
            limit = 10 if request.endpoint == "auth.login" else 5
            address = request.remote_addr or "unknown"
            if os.getenv("VERCEL") == "1":
                address = request.headers.get("X-Vercel-Forwarded-For", address).split(",")[0].strip()
            if not auth.allowed(request.endpoint, address, limit):
                return error_response("rate_limit", "尝试过多，请稍后再试", 429)


def fields(*names):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValueError("请求格式不正确")
    for name in names:
        value = data.get(name)
        if not isinstance(value, str) or not value or len(value) > 320 or not value.isprintable():
            raise ValueError("请检查输入内容")
    if len(data["password"]) > 128:
        raise ValueError("密码过长")
    return [data[name] for name in names]


@bp.get("/csrf")
def csrf():
    return success_response({"csrfToken": generate_csrf()})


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
def me():
    user = auth.current_user(session.get("sid"))
    if not user:
        session.pop("sid", None)
        return error_response("unauthenticated", "请先登录", 401)
    return success_response({"user": user})


@bp.post("/logout")
def logout():
    if "sid" in session:
        auth.logout(session["sid"])
    session.clear()
    return success_response({"csrfToken": generate_csrf()})
