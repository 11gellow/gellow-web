"""Consistent JSON responses and application-level error handling."""
from flask import current_app, jsonify
from werkzeug.exceptions import HTTPException

HTTP_ERROR_DETAILS = {
    400: ("bad_request", "Invalid request"),
    401: ("unauthorized", "Authentication required"),
    403: ("forbidden", "Permission denied"),
    404: ("not_found", "Resource not found"),
    405: ("method_not_allowed", "Method not allowed"),
    409: ("conflict", "Request conflicts with current state"),
    413: ("payload_too_large", "Request body is too large"),
    415: ("unsupported_media_type", "Unsupported content type"),
    422: ("unprocessable_entity", "Request could not be processed"),
    429: ("too_many_requests", "Too many requests"),
}
INTERNAL_ERROR = ("internal_error", "Internal server error")


def success_response(data: dict[str, object], status: int = 200):
    payload = data.copy()
    payload["ok"] = True
    response = jsonify(payload)
    response.status_code = status
    response.headers["Cache-Control"] = 'no-store'
    return response


def error_response(code: str, message: str, status: int):
    payload = {
        "ok" : False,
        "error" : {
            "code" : code,
            "message" : message
        }
    }
    response = jsonify(payload)
    response.status_code = status
    response.headers["Cache-Control"] = 'no-store'
    return response


def handle_http_error(error: HTTPException):
    status = error.code or 500
    if status >= 500:
        code, message = INTERNAL_ERROR
    else:
        code, message = HTTP_ERROR_DETAILS.get(status, ("http_error", "Request failed"))
    response = error_response(code, message, status)
    for name, value in error.get_headers():
        if name.lower() in {"allow", "retry-after", "www-authenticate"}:
            response.headers.add(name, value)
    return response


def _handle_unexpected_error(error: Exception):
    if isinstance(error, HTTPException):
        return handle_http_error(error)
    current_app.logger.exception("Unhandled application error")
    return error_response(*INTERNAL_ERROR, status=500)


def init_app(app) -> None:
    app.register_error_handler(HTTPException, handle_http_error)
    app.register_error_handler(Exception, _handle_unexpected_error)
