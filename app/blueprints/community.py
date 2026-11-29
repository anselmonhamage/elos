"""Blueprint da Comunidade Dev: publicações técnicas, reações, favoritos e comentários."""

from __future__ import annotations

from typing import Any, Dict, Optional

from flask import Blueprint, jsonify, request
from flask_login import current_user

from app import db
from app.auth.decorators import api_login_required
from app.forms import DevPostForm
from app.models import DevPost, PostComment
from app.services import community_service

community_bp = Blueprint("community", __name__)


def _parse_int(raw: Optional[str], default: int, min_val: int = 1, max_val: int = 50) -> int:
    try:
        return max(min_val, min(int(raw or default), max_val))
    except (TypeError, ValueError):
        return default


def _first_form_error(form) -> str:
    for errors in form.errors.values():
        if errors:
            return str(errors[0])
    return "Dados inválidos. Verifique os campos da publicação."


@community_bp.route("/api/posts", methods=["GET"])
def list_posts():
    """Lista publicações técnicas do feed respeitando escopo e privacidade."""
    is_auth = bool(current_user.is_authenticated)
    viewer = current_user if is_auth else None

    default_scope = "following" if is_auth else "explore"
    scope = (request.args.get("scope") or default_scope).strip().lower()
    if scope not in ("following", "explore", "bookmarks"):
        scope = default_scope

    post_type = (request.args.get("type") or "").strip().lower() or None
    tag = (request.args.get("tag") or "").strip() or None
    search = (request.args.get("q") or "").strip() or None
    page = _parse_int(request.args.get("page"), default=1, min_val=1, max_val=10000)
    per_page = _parse_int(request.args.get("per_page"), default=15, min_val=1, max_val=50)

    result = community_service.list_feed(
        viewer,
        scope=scope,
        post_type=post_type,
        tag=tag,
        search=search,
        bookmarked_only=(scope == "bookmarks"),
        page=page,
        per_page=per_page,
    )
    pagination = {k: v for k, v in result.items() if k != "items"}
    return (
        jsonify(
            {
                "success": True,
                "posts": result["items"],
                "items": result["items"],
                "pagination": pagination,
            }
        ),
        200,
    )


@community_bp.route("/api/posts", methods=["POST"])
@api_login_required
def create_post():
    """Cria uma nova publicação técnica (DevPost) via FormData ou JSON."""
    if request.is_json:
        data: Dict[str, Any] = dict(request.get_json(silent=True) or {})
    else:
        form = DevPostForm()
        if not form.validate_on_submit():
            return jsonify({"success": False, "error": _first_form_error(form)}), 400
        data = {
            "post_type": form.post_type.data or "milestone",
            "title": form.title.data,
            "body": form.body.data,
            "code_snippet": form.code_snippet.data,
            "code_language": form.code_language.data,
            "tags": form.tags.data,
            "visibility": form.visibility.data or "public",
            "celebration_space_slug": form.celebration_space_slug.data,
        }

    post, err = community_service.create_post(current_user, data)
    if err or not post:
        return jsonify({"success": False, "error": err or "Erro ao criar publicação."}), 400

    return (
        jsonify(
            {
                "success": True,
                "message": "Partilha publicada com sucesso!",
                "post": post.to_dict(current_user_id=current_user.id, include_comments=False),
            }
        ),
        201,
    )


@community_bp.route("/api/posts/<int:post_id>", methods=["GET"])
def get_post_detail(post_id: int):
    """Retorna detalhe de uma publicação e seus comentários se visível ao utilizador."""
    post = db.session.get(DevPost, post_id)
    if not post:
        return jsonify({"success": False, "error": "Publicação não encontrada."}), 404

    viewer = current_user if current_user.is_authenticated else None
    if not community_service.can_view_post(post, viewer):
        return jsonify({"success": False, "error": "Você não tem permissão para visualizar esta publicação."}), 403

    post_data = post.to_dict(
        current_user_id=viewer.id if viewer else None,
        include_comments=True,
    )
    return (
        jsonify(
            {
                "success": True,
                "post": post_data,
                "comments": post_data.get("comments", []),
            }
        ),
        200,
    )


@community_bp.route("/api/posts/<int:post_id>", methods=["DELETE"])
@community_bp.route("/api/posts/<int:post_id>/delete", methods=["POST", "DELETE"])
@api_login_required
def delete_post(post_id: int):
    """Elimina uma publicação técnica (autor ou administrador)."""
    post = db.session.get(DevPost, post_id)
    if not post:
        return jsonify({"success": False, "error": "Publicação não encontrada."}), 404

    if current_user.id != post.user_id and not current_user.is_admin:
        return jsonify({"success": False, "error": "Não tem permissão para eliminar esta publicação."}), 403

    ok, msg = community_service.delete_post(post_id, current_user)
    if not ok:
        return jsonify({"success": False, "error": msg}), 400

    return jsonify({"success": True, "message": msg}), 200


@community_bp.route("/api/posts/<int:post_id>/react", methods=["POST"])
@api_login_required
def react_to_post(post_id: int):
    """Alterna ou substitui a reação do utilizador numa publicação visível."""
    post = db.session.get(DevPost, post_id)
    if not post:
        return jsonify({"success": False, "error": "Publicação não encontrada."}), 404

    if not community_service.can_view_post(post, current_user):
        return jsonify({"success": False, "error": "Publicação inacessível."}), 403

    payload = request.get_json(silent=True) or {}
    reaction_type = str(
        payload.get("reaction_type") or request.form.get("reaction_type") or "heart"
    ).strip().lower()

    ok, msg, meta = community_service.toggle_reaction(
        post_id,
        current_user,
        reaction_type=reaction_type,
    )
    if not ok:
        return jsonify({"success": False, "error": msg}), 400

    return jsonify({"success": True, "message": msg, **meta}), 200


@community_bp.route("/api/posts/<int:post_id>/bookmark", methods=["POST"])
@api_login_required
def bookmark_post(post_id: int):
    """Guarda ou remove uma publicação dos favoritos do utilizador."""
    post = db.session.get(DevPost, post_id)
    if not post:
        return jsonify({"success": False, "error": "Publicação não encontrada."}), 404

    if not community_service.can_view_post(post, current_user):
        return jsonify({"success": False, "error": "Publicação inacessível."}), 403

    ok, msg, bookmarked = community_service.toggle_bookmark(post_id, current_user)
    if not ok:
        return jsonify({"success": False, "error": msg}), 400

    return (
        jsonify(
            {
                "success": True,
                "message": msg,
                "bookmarked": bookmarked,
                "is_bookmarked": bookmarked,
            }
        ),
        200,
    )


@community_bp.route("/api/posts/<int:post_id>/comments", methods=["GET"])
def list_post_comments(post_id: int):
    """Lista os comentários de uma publicação respeitando privacidade."""
    post = db.session.get(DevPost, post_id)
    if not post:
        return jsonify({"success": False, "error": "Publicação não encontrada."}), 404

    viewer = current_user if current_user.is_authenticated else None
    if not community_service.can_view_post(post, viewer):
        return jsonify({"success": False, "error": "Publicação inacessível."}), 403

    comments = [c.to_dict() for c in post.comments.all()]
    return (
        jsonify(
            {
                "success": True,
                "comments": comments,
                "comments_count": len(comments),
            }
        ),
        200,
    )


@community_bp.route("/api/posts/<int:post_id>/comments", methods=["POST"])
@api_login_required
def add_post_comment(post_id: int):
    """Adiciona um comentário a uma publicação visível."""
    post = db.session.get(DevPost, post_id)
    if not post:
        return jsonify({"success": False, "error": "Publicação não encontrada."}), 404

    if not community_service.can_view_post(post, current_user):
        return jsonify({"success": False, "error": "Publicação inacessível."}), 403

    payload = request.get_json(silent=True) or {}
    content = str(
        payload.get("content") if "content" in payload else request.form.get("content", "")
    )
    comment, err = community_service.add_comment(post_id, current_user, content)
    if err or not comment:
        return jsonify({"success": False, "error": err or "Erro ao publicar comentário."}), 400

    return (
        jsonify(
            {
                "success": True,
                "message": "Comentário publicado!",
                "comment": comment.to_dict(),
                "comments_count": post.comments_count,
            }
        ),
        201,
    )


def _handle_delete_comment(comment_id: int, expected_post_id: Optional[int] = None):
    comment = db.session.get(PostComment, comment_id)
    if not comment or (expected_post_id is not None and comment.post_id != expected_post_id):
        return jsonify({"success": False, "error": "Comentário não encontrado."}), 404

    if (
        current_user.id != comment.user_id
        and current_user.id != comment.post.user_id
        and not current_user.is_admin
    ):
        return jsonify({"success": False, "error": "Não tem permissão para remover este comentário."}), 403

    ok, msg = community_service.delete_comment(comment_id, current_user)
    if not ok:
        return jsonify({"success": False, "error": msg}), 400

    return jsonify({"success": True, "message": msg}), 200


@community_bp.route("/api/posts/comments/<int:comment_id>", methods=["DELETE"])
@community_bp.route("/api/posts/comments/<int:comment_id>/delete", methods=["POST", "DELETE"])
@community_bp.route("/api/comments/<int:comment_id>", methods=["DELETE"])
@api_login_required
def delete_comment(comment_id: int):
    """Elimina um comentário (autor do comentário, autor do post ou admin)."""
    return _handle_delete_comment(comment_id)


@community_bp.route("/api/posts/<int:post_id>/comments/<int:comment_id>", methods=["DELETE"])
@api_login_required
def delete_post_comment(post_id: int, comment_id: int):
    """Elimina um comentário vinculado a um post específico."""
    return _handle_delete_comment(comment_id, expected_post_id=post_id)
