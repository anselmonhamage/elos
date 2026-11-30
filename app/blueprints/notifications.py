"""Blueprint de notificações in-app e pedidos pendentes de seguimento."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from flask import Blueprint, jsonify, request
from flask_login import current_user

from app.auth.decorators import api_login_required
from app.services import follow_service, notification_service

notifications_bp = Blueprint("notifications", __name__)


def _as_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    return str(value).strip().lower() in ("true", "1", "yes", "on", "y")


def _parse_limit(raw: Optional[str], default: int = 30) -> int:
    try:
        return max(1, min(int(raw or default), 100))
    except (TypeError, ValueError):
        return default


@notifications_bp.route("/api/notifications", methods=["GET"])
@api_login_required
def list_notifications():
    """Lista notificações recentes, total de não lidas e pedidos pendentes de seguimento."""
    unread_only = _as_bool(request.args.get("unread_only"), default=False)
    limit = _parse_limit(request.args.get("limit"), default=30)

    notifs = notification_service.list_for_user(
        current_user.id,
        unread_only=unread_only,
        limit=limit,
    )
    unread_count = notification_service.count_unread(current_user.id)

    pending_links = follow_service.list_pending_requests(current_user.id)
    pending_requests: List[Dict[str, Any]] = []
    for link in pending_links:
        follower = link.follower
        pending_requests.append(
            {
                "id": link.id,
                "follow_id": link.id,
                "follower_id": link.follower_id,
                "follower_name": follower.name if follower else "Membro",
                "follower_username": follower.username if follower else "",
                "follower_initials": follower.initials if follower else "EL",
                "follower_avatar": follower.profile_image if follower else None,
                "created_at": link.created_at.strftime("%d/%m/%Y %H:%M") if link.created_at else "",
            }
        )

    return (
        jsonify(
            {
                "success": True,
                "notifications": [n.to_dict() for n in notifs],
                "unread_count": unread_count,
                "pending_requests": pending_requests,
            }
        ),
        200,
    )


@notifications_bp.route("/api/notifications/read", methods=["POST"])
@api_login_required
def mark_notifications_read():
    """Marca uma notificação específica (notification_id) ou todas como lidas."""
    payload = request.get_json(silent=True) or {}
    raw_id = (
        payload.get("notification_id")
        if "notification_id" in payload
        else request.form.get("notification_id")
    )

    notification_id: Optional[int] = None
    if raw_id is not None and str(raw_id).strip() != "":
        if isinstance(raw_id, bool):
            return jsonify({"success": False, "error": "ID de notificação inválido."}), 400
        try:
            notification_id = int(raw_id)
        except (TypeError, ValueError):
            return jsonify({"success": False, "error": "ID de notificação inválido."}), 400

    marked_count = notification_service.mark_as_read(
        current_user.id,
        notification_id=notification_id,
    )
    unread_count = notification_service.count_unread(current_user.id)

    return (
        jsonify(
            {
                "success": True,
                "marked_count": marked_count,
                "unread_count": unread_count,
            }
        ),
        200,
    )
