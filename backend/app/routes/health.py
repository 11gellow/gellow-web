from flask import Blueprint, current_app

from ..responses import success_response

health_bp = Blueprint("health", __name__)


def build_health_payload(service_name: str) -> dict[str, object]:
    return {"ok": True, "service": service_name}


@health_bp.get("/api/health")
def health_check():
    # Liveness only: there is no database dependency in this slice.
    return success_response(build_health_payload(current_app.config["SITE_NAME"]))
