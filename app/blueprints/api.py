"""Blueprint de API JSON: reações em felicitações e pesquisa global."""

from __future__ import annotations

from typing import Any, Dict, List

from flask import Blueprint, jsonify, request
from flask_login import current_user

from app import db
from app.models import Wish
from app.services import (
    celebration_service,
    community_service,
    user_service,
    wish_service,
)

api_bp = Blueprint("api", __name__, url_prefix="/api")


def _get_client_ip() -> str:
    forwarded = request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
    return forwarded or request.remote_addr or "127.0.0.1"


@api_bp.route("/wishes/<int:wish_id>/react", methods=["POST"])
@api_bp.route("/wishes/like/<int:wish_id>", methods=["POST"])
def react_to_wish(wish_id: int):
    """Alterna/substitui reação em uma felicitação respeitando privacidade do espaço."""
    wish = db.session.get(Wish, wish_id)
    if not wish:
        return jsonify({"success": False, "error": "Felicitação não encontrada."}), 404

    payload = request.get_json(silent=True) or {}
    invite_token = (
        str(
            payload.get("invite_token")
            or request.form.get("invite_token")
            or request.args.get("invite")
            or ""
        ).strip()
        or None
    )
    viewer = current_user if current_user.is_authenticated else None

    if not celebration_service.can_view_space(wish.space, viewer, invite_token=invite_token):
        return (
            jsonify(
                {
                    "success": False,
                    "error": "Não tem permissão para interagir com felicitações deste espaço.",
                }
            ),
            403,
        )

    reaction_type = str(
        payload.get("reaction_type") or request.form.get("reaction_type") or "heart"
    ).strip().lower()

    ok, msg, meta = wish_service.react_to_wish(
        wish_id,
        reaction_type=reaction_type,
        user_id=viewer.id if viewer else None,
        client_ip=_get_client_ip(),
    )
    if not ok:
        return jsonify({"success": False, "error": msg}), 400

    return (
        jsonify(
            {
                "success": True,
                "message": msg,
                "likes": meta.get("likes", 0),
                "reacted": meta.get("reacted", False),
                "is_liked": meta.get("my_reaction") is not None,
                "my_reaction": meta.get("my_reaction"),
                "reaction_counts": meta.get("reaction_counts", {}),
            }
        ),
        200,
    )


@api_bp.route("/search", methods=["GET"])
def global_search():
    """Pesquisa global por pessoas, espaços visíveis e publicações visíveis respeitando privacidade."""
    query = (request.args.get("q") or "").strip()
    if not query:
        return jsonify({"success": True, "query": "", "users": [], "spaces": [], "posts": []}), 200

    is_auth = bool(current_user.is_authenticated)
    viewer = current_user if is_auth else None

    users = [u.to_dict() for u in user_service.search_users(query, limit=6)]

    # Espaços visíveis: públicos + (se autenticado) próprios e followers de quem o utilizador segue
    seen_space_ids: set[int] = set()
    visible_spaces: List[Dict[str, Any]] = []
    space_scopes = ("following", "explore") if is_auth else ("explore",)
    for scope in space_scopes:
        page_res = celebration_service.list_visible_spaces(
            viewer,
            scope=scope,
            search=query,
            page=1,
            per_page=6,
        )
        for sp in page_res["items"]:
            if sp.id not in seen_space_ids:
                seen_space_ids.add(sp.id)
                visible_spaces.append(sp.to_dict(include_invite=False))
                if len(visible_spaces) >= 6:
                    break
        if len(visible_spaces) >= 6:
            break

    # Publicações visíveis: públicas + (se autenticado) próprias e followers de quem o utilizador segue
    seen_post_ids: set[int] = set()
    visible_posts: List[Dict[str, Any]] = []
    post_scopes = ("following", "explore") if is_auth else ("explore",)
    for scope in post_scopes:
        feed_res = community_service.list_feed(
            viewer,
            scope=scope,
            search=query,
            page=1,
            per_page=6,
        )
        for post_dict in feed_res["items"]:
            pid = post_dict["id"]
            if pid not in seen_post_ids:
                seen_post_ids.add(pid)
                visible_posts.append(post_dict)
                if len(visible_posts) >= 6:
                    break
        if len(visible_posts) >= 6:
            break

    return (
        jsonify(
            {
                "success": True,
                "query": query,
                "users": users,
                "spaces": visible_spaces,
                "posts": visible_posts,
            }
        ),
        200,
    )
