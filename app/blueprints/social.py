"""Blueprint de perfil público e grafo social (seguir, pedidos, seguidores e descoberta)."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from flask import Blueprint, abort, jsonify, render_template, request
from flask_login import current_user

from app.auth.decorators import api_login_required
from app.models import Follow, User
from app.services import celebration_service, community_service, follow_service, user_service

social_bp = Blueprint("social", __name__)


def _resolve_target_user(identifier: str) -> Optional[User]:
    raw = str(identifier or "").strip()
    if raw.isdigit():
        by_id = user_service.get_by_id(int(raw))
        if by_id is not None:
            return by_id
    return user_service.get_by_username(raw)


def _serialize_follow_request(link: Follow) -> Dict[str, Any]:
    follower = link.follower
    return {
        "id": link.id,
        "follow_id": link.id,
        "follower_id": link.follower_id,
        "status": link.status,
        "created_at": link.created_at.strftime("%d/%m/%Y %H:%M") if link.created_at else "",
        "follower_name": follower.name if follower else "Dev",
        "follower_username": follower.username if follower else "",
        "follower_initials": follower.initials if follower else "EL",
        "follower_avatar": follower.profile_image if follower else None,
        "follower_headline": (follower.headline or "Profissional de Tecnologia") if follower else "",
        "follower": follower.to_dict() if follower else None,
    }


def _parse_limit(raw: Optional[str], default: int = 12, max_val: int = 30) -> int:
    try:
        return max(1, min(int(raw or default), max_val))
    except (TypeError, ValueError):
        return default


@social_bp.route("/@<username>", methods=["GET"])
@social_bp.route("/u/<username>", methods=["GET"])
def profile_page(username: str):
    """Página pública/privada de perfil Dev exibindo espaços e publicações visíveis."""
    profile_user = user_service.get_by_username(username)
    if not profile_user or not profile_user.is_active_account:
        abort(404)

    viewer = current_user if current_user.is_authenticated else None
    viewer_id = viewer.id if viewer else None
    is_own_profile = bool(viewer_id and viewer_id == profile_user.id)
    relationship_status = follow_service.get_relationship_status(viewer_id, profile_user.id)

    can_view_private_content = (
        not profile_user.is_private_account
        or is_own_profile
        or bool(viewer and viewer.is_admin)
        or relationship_status == "following"
    )

    spaces_page = celebration_service.list_visible_spaces(
        viewer,
        owner_id=profile_user.id,
        page=1,
        per_page=30,
    )
    spaces = [sp.to_dict(include_invite=False) for sp in spaces_page["items"]]

    posts_page = community_service.list_feed(
        viewer,
        author_id=profile_user.id,
        page=1,
        per_page=30,
    )
    posts = posts_page["items"]

    counts = follow_service.get_counts(profile_user.id)
    counts["spaces"] = spaces_page["total"]
    counts["posts"] = posts_page["total"]

    return render_template(
        "profile.html",
        profile_user=profile_user,
        is_own_profile=is_own_profile,
        relationship_status=relationship_status,
        counts=counts,
        spaces=spaces,
        posts=posts,
        can_view_private_content=can_view_private_content,
    )


@social_bp.route("/api/social/follow/<identifier>", methods=["POST", "DELETE"])
@api_login_required
def follow_or_unfollow(identifier: str):
    """Segue (POST) ou deixa de seguir (DELETE) um utilizador por ID ou @username."""
    target = _resolve_target_user(identifier)
    if not target:
        return jsonify({"success": False, "error": "Utilizador não encontrado."}), 404

    if request.method == "DELETE":
        return _execute_unfollow(target)

    ok, msg, status = follow_service.follow_user(current_user, target)
    if not ok or not status:
        return jsonify({"success": False, "error": msg}), 400

    counts = follow_service.get_counts(target.id)
    rel_status = "following" if status == "accepted" else "pending"
    return (
        jsonify(
            {
                "success": True,
                "message": msg,
                "status": status,
                "relationship_status": rel_status,
                "followers_count": counts["followers"],
                "counts": counts,
            }
        ),
        200,
    )


def _execute_unfollow(target: User):
    ok, msg = follow_service.unfollow_user(current_user.id, target.id)
    if not ok:
        return jsonify({"success": False, "error": msg}), 400

    counts = follow_service.get_counts(target.id)
    return (
        jsonify(
            {
                "success": True,
                "message": msg,
                "status": "none",
                "relationship_status": "none",
                "followers_count": counts["followers"],
                "counts": counts,
            }
        ),
        200,
    )


@social_bp.route("/api/social/unfollow/<identifier>", methods=["POST"])
@api_login_required
def unfollow(identifier: str):
    """Remove seguimento ou cancela pedido pendente por ID ou @username."""
    target = _resolve_target_user(identifier)
    if not target:
        return jsonify({"success": False, "error": "Utilizador não encontrado."}), 404
    return _execute_unfollow(target)


@social_bp.route("/api/social/requests", methods=["GET"])
@api_login_required
def list_follow_requests():
    """Lista pedidos pendentes de seguimento recebidos pelo utilizador autenticado."""
    pending = follow_service.list_pending_requests(current_user.id)
    items = [_serialize_follow_request(link) for link in pending]
    return jsonify({"success": True, "requests": items, "count": len(items)}), 200


@social_bp.route("/api/social/requests/<int:follow_id>/accept", methods=["POST"])
@api_login_required
def accept_follow_request(follow_id: int):
    """Aceita um pedido de seguimento pendente."""
    ok, msg = follow_service.respond_to_request(current_user.id, follow_id, accept=True)
    if not ok:
        return jsonify({"success": False, "error": msg}), 404
    return (
        jsonify(
            {
                "success": True,
                "message": msg,
                "counts": follow_service.get_counts(current_user.id),
            }
        ),
        200,
    )


@social_bp.route("/api/social/requests/<int:follow_id>/reject", methods=["POST"])
@api_login_required
def reject_follow_request(follow_id: int):
    """Recusa um pedido de seguimento pendente."""
    ok, msg = follow_service.respond_to_request(current_user.id, follow_id, accept=False)
    if not ok:
        return jsonify({"success": False, "error": msg}), 404
    return (
        jsonify(
            {
                "success": True,
                "message": msg,
                "counts": follow_service.get_counts(current_user.id),
            }
        ),
        200,
    )


def _list_social_connections(username: str, list_type: str):
    target = user_service.get_by_username(username)
    if not target or not target.is_active_account:
        return jsonify({"success": False, "error": "Utilizador não encontrado."}), 404

    viewer_id = current_user.id if current_user.is_authenticated else None
    is_admin = bool(current_user.is_authenticated and current_user.is_admin)
    can_view = (
        not target.is_private_account
        or viewer_id == target.id
        or is_admin
        or follow_service.is_following(viewer_id, target.id)
    )
    if not can_view:
        return (
            jsonify(
                {
                    "success": False,
                    "error": "Esta conta é privada. Siga e aguarde aprovação para visualizar estas conexões.",
                }
            ),
            403,
        )

    members = (
        follow_service.list_followers(target.id)
        if list_type == "followers"
        else follow_service.list_following(target.id)
    )
    serialized: List[Dict[str, Any]] = []
    for member in members:
        payload = member.to_dict()
        payload["relationship_status"] = follow_service.get_relationship_status(viewer_id, member.id)
        serialized.append(payload)

    return jsonify({"success": True, "users": serialized, "total": len(serialized)}), 200


@social_bp.route("/api/social/users/<username>/followers", methods=["GET"])
def user_followers(username: str):
    """Lista seguidores aceitos de um utilizador respeitando conta privada."""
    return _list_social_connections(username, "followers")


@social_bp.route("/api/social/users/<username>/following", methods=["GET"])
def user_following(username: str):
    """Lista utilizadores seguidos por um perfil respeitando conta privada."""
    return _list_social_connections(username, "following")


@social_bp.route("/api/social/discover", methods=["GET"])
def discover_devs():
    """Pesquisa desenvolvedores por termo ou retorna sugestões da comunidade."""
    q = (request.args.get("q") or "").strip()
    limit = _parse_limit(request.args.get("limit"), default=12, max_val=30)
    viewer_id = current_user.id if current_user.is_authenticated else None

    if q:
        matched = user_service.search_users(q, limit=limit, exclude_user_id=viewer_id)
        users: List[Dict[str, Any]] = []
        for member in matched:
            payload = member.to_dict()
            payload["relationship_status"] = follow_service.get_relationship_status(viewer_id, member.id)
            payload["followers_count"] = follow_service.get_counts(member.id)["followers"]
            users.append(payload)
    else:
        users = user_service.get_suggested_devs(viewer_id, limit=limit)

    return jsonify({"success": True, "users": users, "total": len(users)}), 200
