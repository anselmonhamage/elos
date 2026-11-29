"""Blueprint de API JSON: reações em felicitações, terminal interativo, passos e pesquisa global."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from flask import Blueprint, jsonify, request, session
from flask_login import current_user

from app import db
from app.auth.decorators import api_login_required
from app.models import TerminalCommand, Wish
from app.services import (
    admin_service,
    celebration_service,
    community_service,
    terminal_service,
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


def _execute_space_terminal(slug: Optional[str] = None):
    payload = request.get_json(silent=True) or {}

    resolved_slug = slug or payload.get("space_slug") or request.form.get("space_slug")
    if resolved_slug:
        space = celebration_service.get_by_slug(str(resolved_slug))
    else:
        space = celebration_service.get_featured_or_default_space()

    if not space:
        return jsonify({"success": False, "error": "Espaço de celebração não encontrado."}), 404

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

    if not celebration_service.can_view_space(space, viewer, invite_token=invite_token):
        return (
            jsonify(
                {
                    "success": False,
                    "error": "Não tem permissão para aceder ao terminal deste espaço.",
                }
            ),
            403,
        )

    if not (admin_service.get_global_terminal_enabled() and space.terminal_enabled):
        return (
            jsonify(
                {
                    "success": False,
                    "error": "O terminal interativo está desativado neste momento.",
                    "response": "Terminal desativado.",
                }
            ),
            403,
        )

    command_str = str(
        payload.get("command") if "command" in payload else request.form.get("command", "")
    ).strip()

    result = terminal_service.execute_command(space, command_str, actor=viewer)
    if not result.get("success") and "permissão negada" in str(result.get("response", "")).lower():
        return (
            jsonify(
                {
                    "success": False,
                    "error": result["response"],
                    "response": result["response"],
                }
            ),
            403,
        )

    return jsonify(result), 200


@api_bp.route("/spaces/<slug>/terminal", methods=["POST"])
def space_terminal(slug: str):
    """Executa comando no terminal interativo do espaço especificado."""
    return _execute_space_terminal(slug=slug)


@api_bp.route("/terminal", methods=["POST"])
def default_terminal():
    """Executa comando no terminal do espaço especificado em JSON ou no espaço em destaque."""
    return _execute_space_terminal(slug=None)


@api_bp.route("/spaces/<slug>/terminal/commands", methods=["GET"])
@api_login_required
def list_space_terminal_commands(slug: str):
    """Lista comandos customizados do terminal de um espaço para gestão."""
    space = celebration_service.get_by_slug(slug)
    if not space:
        return jsonify({"success": False, "error": "Espaço de celebração não encontrado."}), 404

    if not celebration_service.can_edit_space(space, current_user):
        return jsonify({"success": False, "error": "Não tem permissão para gerir comandos deste espaço."}), 403

    commands = [cmd.to_dict() for cmd in terminal_service.list_commands(space.id)]
    return jsonify({"success": True, "commands": commands}), 200


@api_bp.route("/spaces/<slug>/terminal/commands", methods=["POST"])
@api_login_required
def upsert_space_terminal_command(slug: str):
    """Adiciona ou atualiza um comando personalizado do terminal do espaço."""
    space = celebration_service.get_by_slug(slug)
    if not space:
        return jsonify({"success": False, "error": "Espaço de celebração não encontrado."}), 404

    if current_user.id != space.owner_id and not current_user.is_admin:
        return (
            jsonify(
                {
                    "success": False,
                    "error": "Apenas o anfitrião do espaço ou um administrador pode gerir comandos.",
                }
            ),
            403,
        )

    payload = request.get_json(silent=True) or {}
    cmd_name = str(payload.get("command") or "").strip().lower()
    cmd_resp = str(payload.get("response") or "").strip()
    if not cmd_name or not cmd_resp:
        return jsonify({"success": False, "error": "Comando e resposta são obrigatórios."}), 400

    existing = TerminalCommand.query.filter_by(space_id=space.id, command=cmd_name).first()
    verb = "edit" if (existing or cmd_name == "poetry") else "add"
    result = terminal_service.execute_command(
        space,
        f"{verb} {cmd_name} {cmd_resp}",
        actor=current_user,
    )
    if not result.get("success"):
        return jsonify({"success": False, "error": result.get("response", "Erro ao guardar comando.")}), 400

    commands = [cmd.to_dict() for cmd in terminal_service.list_commands(space.id)]
    return (
        jsonify(
            {
                "success": True,
                "message": result["response"],
                "commands": commands,
            }
        ),
        200,
    )


@api_bp.route("/spaces/<slug>/terminal/commands/<int:cmd_id>", methods=["DELETE"])
@api_login_required
def delete_space_terminal_command(slug: str, cmd_id: int):
    """Remove um comando personalizado do terminal do espaço."""
    space = celebration_service.get_by_slug(slug)
    if not space:
        return jsonify({"success": False, "error": "Espaço de celebração não encontrado."}), 404

    if current_user.id != space.owner_id and not current_user.is_admin:
        return (
            jsonify(
                {
                    "success": False,
                    "error": "Apenas o anfitrião do espaço ou um administrador pode remover comandos.",
                }
            ),
            403,
        )

    cmd = TerminalCommand.query.filter_by(id=cmd_id, space_id=space.id).first()
    if not cmd:
        return jsonify({"success": False, "error": "Comando não encontrado neste espaço."}), 404

    result = terminal_service.execute_command(space, f"delete {cmd.command}", actor=current_user)
    if not result.get("success"):
        return jsonify({"success": False, "error": result.get("response", "Erro ao remover comando.")}), 400

    return jsonify({"success": True, "message": result["response"]}), 200


@api_bp.route("/steps/active", methods=["POST"])
def set_active_step():
    """Persiste o passo ativo (1..4) do wizard em DB (autenticado) ou sessão (visitante)."""
    payload = request.get_json(silent=True) or {}
    raw_step = payload.get("step") if "step" in payload else request.form.get("step")

    if isinstance(raw_step, bool) or raw_step is None:
        return jsonify({"success": False, "error": "O passo ativo deve ser um número entre 1 e 4."}), 400

    try:
        step = int(raw_step)
    except (TypeError, ValueError):
        return jsonify({"success": False, "error": "O passo ativo deve ser um número entre 1 e 4."}), 400

    if not (1 <= step <= 4):
        return jsonify({"success": False, "error": "O passo ativo deve ser um número entre 1 e 4."}), 400

    if current_user.is_authenticated:
        if not user_service.update_active_step(current_user, step):
            return jsonify({"success": False, "error": "Não foi possível atualizar o passo ativo."}), 400
    else:
        session["active_step"] = step

    return jsonify({"success": True, "active_step": step}), 200


@api_bp.route("/search", methods=["GET"])
def global_search():
    """Pesquisa global por devs, espaços visíveis e publicações visíveis respeitando privacidade."""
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
