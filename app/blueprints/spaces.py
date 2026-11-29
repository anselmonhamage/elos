"""Blueprint de Espaços de Celebração, Galeria, Mensagem Especial, Convites e Mural."""

from __future__ import annotations

from typing import Any, Dict

from flask import Blueprint, abort, jsonify, render_template, request, session
from flask_login import current_user

from app import db
from app.auth.decorators import api_login_required
from app.forms import (
    CelebrationSpaceForm,
    SpecialMessageSectionForm,
    WelcomeSectionForm,
    WishForm,
)
from app.models import Wish
from app.services import (
    admin_service,
    celebration_service,
    follow_service,
    terminal_service,
    wish_service,
)

spaces_bp = Blueprint("spaces", __name__)


def _as_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    return str(value).strip().lower() in ("true", "1", "yes", "on", "y")


def _first_form_error(form) -> str:
    for errors in form.errors.values():
        if errors:
            return str(errors[0])
    return "Dados inválidos. Verifique os campos enviados."


def _get_client_ip() -> str:
    forwarded = request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
    return forwarded or request.remote_addr or "127.0.0.1"


@spaces_bp.route("/celebrations/<slug>", methods=["GET"])
@spaces_bp.route("/c/<slug>", methods=["GET"])
@spaces_bp.route("/s/<slug>", methods=["GET"])
def view_space(slug: str):
    """Renderiza a experiência de 4 passos do Espaço de Celebração respeitando privacidade."""
    space = celebration_service.get_by_slug(slug)
    if not space:
        abort(404)

    invite_token = (request.args.get("invite") or "").strip() or None
    viewer = current_user if current_user.is_authenticated else None

    if not celebration_service.can_view_space(space, viewer, invite_token=invite_token):
        relationship_status = follow_service.get_relationship_status(
            viewer.id if viewer else None,
            space.owner_id,
        )
        return (
            render_template(
                "space_locked.html",
                space=space,
                relationship_status=relationship_status,
            ),
            403,
        )

    can_edit = celebration_service.can_edit_space(space, viewer)
    can_wish, wish_restriction_reason = celebration_service.can_wish_in_space(
        space,
        viewer,
        invite_token=invite_token,
    )
    terminal_enabled = admin_service.get_global_terminal_enabled() and bool(space.terminal_enabled)
    terminal_cmds = terminal_service.list_commands(space.id) if can_edit else []
    wishes = wish_service.list_wishes_for_space(
        space.id,
        current_user_id=viewer.id if viewer else None,
        client_ip=_get_client_ip(),
    )

    raw_step = viewer.active_step if viewer else session.get("active_step", 1)
    active_step = raw_step if isinstance(raw_step, int) and 1 <= raw_step <= 4 else 1
    if active_step == 3 and not terminal_enabled:
        active_step = 1

    welcome_form = WelcomeSectionForm(
        title=space.welcome_title,
        content=space.welcome_content,
        image_fit=space.image_fit or "contain",
    )
    special_msg_form = SpecialMessageSectionForm(
        title=space.special_title,
        content=space.special_content,
    )
    wish_form = WishForm(
        author=viewer.name if viewer else "",
        role=(viewer.headline or "") if viewer else "",
    )
    space_settings_form = CelebrationSpaceForm(obj=space)

    return render_template(
        "space.html",
        space=space,
        can_edit=can_edit,
        can_wish=can_wish,
        wish_restriction_reason=wish_restriction_reason,
        terminal_enabled=terminal_enabled,
        terminal_cmds=terminal_cmds,
        wishes=wishes,
        active_step=active_step,
        invite_token=invite_token,
        welcome_form=welcome_form,
        special_msg_form=special_msg_form,
        wish_form=wish_form,
        space_settings_form=space_settings_form,
    )


@spaces_bp.route("/spaces/create", methods=["POST"])
@api_login_required
def create_space():
    """Cria um novo Espaço de Celebração via FormData ou JSON."""
    if request.is_json:
        payload = request.get_json(silent=True) or {}
        data: Dict[str, Any] = dict(payload)
        if "terminal_enabled" in data:
            data["terminal_enabled"] = _as_bool(data["terminal_enabled"], default=True)
    else:
        form = CelebrationSpaceForm()
        if not form.validate_on_submit():
            return jsonify({"success": False, "error": _first_form_error(form)}), 400

        if "terminal_enabled" in request.form:
            terminal_enabled = _as_bool(request.form.get("terminal_enabled"), default=False)
        elif "welcome_title" in request.form or "special_title" in request.form:
            terminal_enabled = False
        else:
            terminal_enabled = True

        data = {
            "title": form.title.data,
            "subtitle": form.subtitle.data,
            "occasion_type": form.occasion_type.data or "birthday",
            "event_date": form.event_date.data,
            "visibility": form.visibility.data or "public",
            "who_can_wish": form.who_can_wish.data or "authenticated",
            "welcome_title": form.welcome_title.data,
            "welcome_content": form.welcome_content.data,
            "special_title": form.special_title.data,
            "special_content": form.special_content.data,
            "terminal_enabled": terminal_enabled,
        }

    space, err = celebration_service.create_space(current_user, data)
    if err or not space:
        return jsonify({"success": False, "error": err or "Erro ao criar espaço de celebração."}), 400

    return (
        jsonify(
            {
                "success": True,
                "message": "Espaço de celebração criado com sucesso!",
                "space": space.to_dict(include_invite=True),
                "redirect_url": f"/celebrations/{space.slug}",
            }
        ),
        201,
    )


@spaces_bp.route("/spaces/<slug>/settings", methods=["POST"])
@api_login_required
def update_space_settings(slug: str):
    """Atualiza configurações, privacidade e regras do espaço."""
    space = celebration_service.get_by_slug(slug)
    if not space:
        return jsonify({"success": False, "error": "Espaço de celebração não encontrado."}), 404

    if not celebration_service.can_edit_space(space, current_user):
        return jsonify({"success": False, "error": "Não tem permissão para editar este espaço de celebração."}), 403

    if request.is_json:
        payload = request.get_json(silent=True) or {}
        data: Dict[str, Any] = dict(payload)
        if "terminal_enabled" in data:
            data["terminal_enabled"] = _as_bool(data["terminal_enabled"], default=True)
        if "is_archived" in data:
            data["is_archived"] = _as_bool(data["is_archived"], default=False)
    else:
        data = {}
        for key in ("title", "subtitle", "occasion_type", "visibility", "who_can_wish", "event_date"):
            if key in request.form:
                data[key] = request.form.get(key)
        if "terminal_enabled" in request.form:
            data["terminal_enabled"] = _as_bool(request.form.get("terminal_enabled"), default=False)
        elif any(k in request.form for k in ("subtitle", "occasion_type", "visibility", "who_can_wish")):
            data["terminal_enabled"] = False
        if "is_archived" in request.form:
            data["is_archived"] = _as_bool(request.form.get("is_archived"), default=False)

    ok, msg = celebration_service.update_space_settings(space, current_user, data)
    if not ok:
        return jsonify({"success": False, "error": msg}), 400

    include_invite = current_user.id == space.owner_id or current_user.is_admin
    return (
        jsonify(
            {
                "success": True,
                "message": msg,
                "space": space.to_dict(include_invite=include_invite),
            }
        ),
        200,
    )


@spaces_bp.route("/spaces/<slug>/welcome", methods=["POST"])
@api_login_required
def update_welcome(slug: str):
    """Atualiza título, texto de boas-vindas e imagens locais da galeria do espaço."""
    space = celebration_service.get_by_slug(slug)
    if not space:
        return jsonify({"success": False, "error": "Espaço de celebração não encontrado."}), 404

    if not celebration_service.can_edit_space(space, current_user):
        return jsonify({"success": False, "error": "Não tem permissão para editar este espaço."}), 403

    if request.is_json:
        payload = request.get_json(silent=True) or {}
        title = str(payload.get("title") or "")
        content = str(payload.get("content") or "")
        image_fit = str(payload.get("image_fit") or space.image_fit or "contain")
        append_images = _as_bool(payload.get("append_images"), default=True)
        uploaded_files = []
    else:
        title = str(request.form.get("title") or "")
        content = str(request.form.get("content") or "")
        image_fit = str(request.form.get("image_fit") or space.image_fit or "contain")
        if "append_images" in request.form:
            append_images = _as_bool(request.form.get("append_images"), default=False)
        elif "image_fit" in request.form:
            append_images = False
        else:
            append_images = True
        uploaded_files = request.files.getlist("images") or request.files.getlist("image")

    ok, msg, meta = celebration_service.update_welcome_section(
        space,
        current_user,
        title=title,
        content=content,
        image_fit=image_fit,
        uploaded_files=uploaded_files,
        append_images=append_images,
    )
    if not ok:
        return jsonify({"success": False, "error": msg}), 400

    return (
        jsonify(
            {
                "success": True,
                "message": msg,
                "title": space.welcome_title,
                "content": space.welcome_content,
                "images": meta.get("images_urls", space.get_images_list()),
                "image_fit": meta.get("image_fit", space.image_fit),
            }
        ),
        200,
    )


@spaces_bp.route("/spaces/<slug>/welcome/delete-image", methods=["POST"])
@api_login_required
def delete_welcome_image(slug: str):
    """Remove uma imagem específica da galeria local do espaço."""
    space = celebration_service.get_by_slug(slug)
    if not space:
        return jsonify({"success": False, "error": "Espaço de celebração não encontrado."}), 404

    if not celebration_service.can_edit_space(space, current_user):
        return jsonify({"success": False, "error": "Não tem permissão para remover imagens deste espaço."}), 403

    payload = request.get_json(silent=True) or {}
    image_url = str(
        payload.get("filename")
        or payload.get("image_url")
        or request.form.get("filename")
        or request.form.get("image_url")
        or ""
    ).strip()
    if not image_url:
        return jsonify({"success": False, "error": "Informe a imagem a remover."}), 400

    ok, msg, updated_images = celebration_service.delete_welcome_image(
        space,
        current_user,
        image_url,
    )
    if not ok:
        return jsonify({"success": False, "error": msg}), 400

    return jsonify({"success": True, "message": msg, "images": updated_images}), 200


@spaces_bp.route("/spaces/<slug>/special-message", methods=["POST"])
@api_login_required
def update_special_message(slug: str):
    """Atualiza o título e o texto da mensagem especial (Passo 2)."""
    space = celebration_service.get_by_slug(slug)
    if not space:
        return jsonify({"success": False, "error": "Espaço de celebração não encontrado."}), 404

    if not celebration_service.can_edit_space(space, current_user):
        return jsonify({"success": False, "error": "Não tem permissão para editar este espaço."}), 403

    if request.is_json:
        payload = request.get_json(silent=True) or {}
        title = str(payload.get("title") or "")
        content = str(payload.get("content") or "")
    else:
        title = str(request.form.get("title") or "")
        content = str(request.form.get("content") or "")

    ok, msg = celebration_service.update_special_message(
        space,
        current_user,
        title=title,
        content=content,
    )
    if not ok:
        return jsonify({"success": False, "error": msg}), 400

    return (
        jsonify(
            {
                "success": True,
                "message": msg,
                "title": space.special_title,
                "content": space.special_content,
            }
        ),
        200,
    )


@spaces_bp.route("/spaces/<slug>/invite/regenerate", methods=["POST"])
@api_login_required
def regenerate_invite(slug: str):
    """Regenera o token secreto de convite (apenas dono ou admin)."""
    space = celebration_service.get_by_slug(slug)
    if not space:
        return jsonify({"success": False, "error": "Espaço de celebração não encontrado."}), 404

    if current_user.id != space.owner_id and not current_user.is_admin:
        return (
            jsonify(
                {
                    "success": False,
                    "error": "Apenas o proprietário ou um administrador pode regenerar o convite.",
                }
            ),
            403,
        )

    ok, msg, new_token = celebration_service.regenerate_invite_token(space, current_user)
    if not ok or not new_token:
        return jsonify({"success": False, "error": msg}), 400

    invite_url = f"/celebrations/{space.slug}?invite={new_token}"
    return (
        jsonify(
            {
                "success": True,
                "message": msg,
                "invite_token": new_token,
                "invite_url": invite_url,
            }
        ),
        200,
    )


@spaces_bp.route("/spaces/<slug>/delete", methods=["POST", "DELETE"])
@spaces_bp.route("/spaces/<slug>", methods=["DELETE"])
@api_login_required
def delete_space(slug: str):
    """Elimina permanentemente um Espaço de Celebração (dono ou admin)."""
    space = celebration_service.get_by_slug(slug)
    if not space:
        return jsonify({"success": False, "error": "Espaço de celebração não encontrado."}), 404

    if current_user.id != space.owner_id and not current_user.is_admin:
        return (
            jsonify(
                {
                    "success": False,
                    "error": "Apenas o proprietário ou um administrador pode eliminar este espaço.",
                }
            ),
            403,
        )

    ok, msg = celebration_service.delete_space(space, current_user)
    if not ok:
        return jsonify({"success": False, "error": msg}), 400

    return jsonify({"success": True, "message": msg}), 200


@spaces_bp.route("/spaces/<slug>/wishes", methods=["POST"])
@api_login_required
def create_wish(slug: str):
    """Publica uma nova felicitação no mural do espaço."""
    space = celebration_service.get_by_slug(slug)
    if not space:
        return jsonify({"success": False, "error": "Espaço de celebração não encontrado."}), 404

    if request.is_json:
        payload = request.get_json(silent=True) or {}
        author = payload.get("author")
        role = payload.get("role")
        message = str(payload.get("message") or "")
        code_snippet = payload.get("code_snippet")
        invite_token = str(payload.get("invite_token") or request.args.get("invite") or "").strip() or None
    else:
        author = request.form.get("author")
        role = request.form.get("role")
        message = str(request.form.get("message") or "")
        code_snippet = request.form.get("code_snippet")
        invite_token = (
            str(request.form.get("invite_token") or request.args.get("invite") or "").strip() or None
        )

    can_wish, perm_err = celebration_service.can_wish_in_space(
        space,
        current_user,
        invite_token=invite_token,
    )
    if not can_wish:
        return jsonify({"success": False, "error": perm_err}), 403

    wish, err = wish_service.create_wish(
        space,
        current_user,
        author=author,
        role=role,
        message=message,
        code_snippet=code_snippet,
        invite_token=invite_token,
    )
    if err or not wish:
        return jsonify({"success": False, "error": err or "Erro ao enviar felicitação."}), 400

    return (
        jsonify(
            {
                "success": True,
                "message": "Felicitação publicada no mural!",
                "wish": wish.to_dict(current_user_id=current_user.id, include_replies=True),
            }
        ),
        201,
    )


@spaces_bp.route("/spaces/<slug>/wishes/<int:wish_id>/delete", methods=["POST", "DELETE"])
@spaces_bp.route("/spaces/<slug>/wishes/<int:wish_id>", methods=["DELETE"])
@api_login_required
def delete_wish(slug: str, wish_id: int):
    """Remove uma felicitação validando vínculo com o espaço e autoria/posse."""
    space = celebration_service.get_by_slug(slug)
    if not space:
        return jsonify({"success": False, "error": "Espaço de celebração não encontrado."}), 404

    wish = db.session.get(Wish, wish_id)
    if not wish or wish.space_id != space.id:
        return jsonify({"success": False, "error": "Felicitação não encontrada neste espaço."}), 404

    if current_user.id != wish.user_id and current_user.id != space.owner_id and not current_user.is_admin:
        return jsonify({"success": False, "error": "Não tem permissão para remover esta felicitação."}), 403

    ok, msg = wish_service.delete_wish(wish_id, current_user)
    if not ok:
        return jsonify({"success": False, "error": msg}), 400

    return jsonify({"success": True, "message": msg}), 200


@spaces_bp.route("/spaces/<slug>/wishes/<int:wish_id>/pin", methods=["POST"])
@api_login_required
def toggle_pin_wish(slug: str, wish_id: int):
    """Fixa ou desafixa uma felicitação no topo do mural (dono ou admin)."""
    space = celebration_service.get_by_slug(slug)
    if not space:
        return jsonify({"success": False, "error": "Espaço de celebração não encontrado."}), 404

    wish = db.session.get(Wish, wish_id)
    if not wish or wish.space_id != space.id:
        return jsonify({"success": False, "error": "Felicitação não encontrada neste espaço."}), 404

    if current_user.id != space.owner_id and not current_user.is_admin:
        return (
            jsonify(
                {
                    "success": False,
                    "error": "Apenas o anfitrião do espaço ou um administrador pode fixar felicitações.",
                }
            ),
            403,
        )

    ok, msg, is_pinned = wish_service.toggle_pin_wish(wish_id, current_user)
    if not ok:
        return jsonify({"success": False, "error": msg}), 400

    return jsonify({"success": True, "message": msg, "is_pinned": is_pinned}), 200


@spaces_bp.route("/spaces/<slug>/wishes/<int:wish_id>/reply", methods=["POST"])
@api_login_required
def reply_to_wish(slug: str, wish_id: int):
    """Adiciona uma resposta a uma felicitação do mural."""
    space = celebration_service.get_by_slug(slug)
    if not space:
        return jsonify({"success": False, "error": "Espaço de celebração não encontrado."}), 404

    wish = db.session.get(Wish, wish_id)
    if not wish or wish.space_id != space.id:
        return jsonify({"success": False, "error": "Felicitação não encontrada neste espaço."}), 404

    payload = request.get_json(silent=True) or {}
    content = str(payload.get("content") if "content" in payload else request.form.get("content", ""))
    invite_token = (
        str(
            payload.get("invite_token")
            or request.form.get("invite_token")
            or request.args.get("invite")
            or ""
        ).strip()
        or None
    )

    if not celebration_service.can_view_space(space, current_user, invite_token=invite_token):
        return jsonify({"success": False, "error": "Não tem permissão para aceder a este espaço."}), 403

    reply, err = wish_service.add_reply(
        wish_id,
        current_user,
        content,
        invite_token=invite_token,
    )
    if err or not reply:
        return jsonify({"success": False, "error": err or "Erro ao enviar resposta."}), 400

    return (
        jsonify(
            {
                "success": True,
                "message": "Resposta enviada!",
                "reply": reply.to_dict(),
            }
        ),
        201,
    )
