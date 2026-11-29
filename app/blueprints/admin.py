"""Blueprint administrativo (RBAC estrito 'admin'): métricas, membros, terminal global e destaques."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask_login import current_user

from app.auth.decorators import auth_role
from app.services import admin_service

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.before_request
def _enforce_admin_json_guard():
    """Garante respostas JSON 401/403 consistentes em todas as rotas administrativas."""
    if not current_user.is_authenticated:
        return jsonify({"success": False, "error": "Autenticação obrigatória."}), 401
    if not current_user.has_role("admin"):
        return (
            jsonify(
                {
                    "success": False,
                    "error": "Acesso negado. Permissão necessária: admin.",
                }
            ),
            403,
        )
    return None


@admin_bp.route("/api/metrics", methods=["GET"])
@auth_role("admin")
def get_metrics():
    """Retorna KPIs agregados da instância self-hosted Elos."""
    metrics = admin_service.get_platform_metrics()
    return jsonify({"success": True, "metrics": metrics, **metrics}), 200


@admin_bp.route("/users", methods=["GET"])
@auth_role("admin")
def list_users():
    """Lista membros da plataforma com filtro de pesquisa opcional (?q=...)."""
    search = request.args.get("q")
    users = admin_service.list_users(search=search)
    return jsonify({"success": True, "users": users, "total": len(users)}), 200


@admin_bp.route("/toggle-role/<int:user_id>", methods=["POST"])
@auth_role("admin")
def toggle_writer_role(user_id: int):
    """Atribui ou remove o papel RBAC 'writer' de um membro."""
    ok, msg, meta = admin_service.toggle_writer_role(user_id)
    if not ok:
        status_code = 404 if "não encontrado" in msg.lower() else 400
        return jsonify({"success": False, "error": msg}), status_code
    return jsonify({"success": True, "message": msg, **meta}), 200


@admin_bp.route("/toggle-active/<int:user_id>", methods=["POST"])
@auth_role("admin")
def toggle_user_active(user_id: int):
    """Suspende ou reativa a conta de um membro (bloqueando auto-suspensão e outros admins)."""
    ok, msg, meta = admin_service.toggle_user_active(user_id, actor_id=current_user.id)
    if not ok:
        status_code = 404 if "não encontrado" in msg.lower() else 400
        return jsonify({"success": False, "error": msg}), status_code
    return jsonify({"success": True, "message": msg, **meta}), 200


@admin_bp.route("/toggle-terminal", methods=["POST"])
@auth_role("admin")
def toggle_global_terminal():
    """Alterna o estado global do terminal interativo em toda a plataforma."""
    ok, msg, enabled = admin_service.toggle_global_terminal()
    if not ok:
        return jsonify({"success": False, "error": msg}), 400
    return (
        jsonify(
            {
                "success": True,
                "message": msg,
                "global_terminal_enabled": enabled,
                "terminal_enabled": enabled,
            }
        ),
        200,
    )


@admin_bp.route("/spaces/<int:space_id>/feature", methods=["POST"])
@auth_role("admin")
def toggle_featured_space(space_id: int):
    """Destaca ou remove o destaque de um espaço público de celebração."""
    ok, msg, is_featured = admin_service.toggle_featured_space(space_id)
    if not ok:
        status_code = 404 if "não encontrado" in msg.lower() else 400
        return jsonify({"success": False, "error": msg}), status_code
    return jsonify({"success": True, "message": msg, "is_featured": is_featured}), 200
