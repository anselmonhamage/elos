"""Blueprint de autenticação, gestão de sessão e edição de perfil/conta."""

from __future__ import annotations

from typing import Any, Dict

from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from app.auth.decorators import api_login_required
from app.forms import ChangePasswordForm, LoginForm, ProfileForm, RegisterForm
from app.services import auth_service, user_service

auth_bp = Blueprint("auth", __name__)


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
    return "Dados inválidos. Verifique os campos preenchidos."


@auth_bp.route("/login", methods=["POST"])
def login():
    """Autentica utilizador por e-mail ou @username via FormData ou JSON."""
    if request.is_json:
        payload = request.get_json(silent=True) or {}
        identifier = str(
            payload.get("email")
            or payload.get("identifier")
            or payload.get("username")
            or ""
        ).strip()
        password = str(payload.get("password") or "")
        remember = _as_bool(payload.get("remember_me"), default=False)
        if not identifier or not password:
            return jsonify({"success": False, "error": "Informe seu e-mail ou @username e sua senha."}), 400
    else:
        form = LoginForm()
        if not form.validate_on_submit():
            return jsonify({"success": False, "error": _first_form_error(form)}), 400
        identifier = str(form.email.data or "").strip()
        password = str(form.password.data or "")
        remember = _as_bool(request.form.get("remember_me"), default=False) if "remember_me" in request.form else False

    user, err = auth_service.authenticate(identifier, password)
    if err or not user:
        msg = err or "Credenciais inválidas."
        lower_msg = msg.lower()
        status_code = 403 if ("suspensa" in lower_msg or "inativa" in lower_msg) else 401
        return jsonify({"success": False, "error": msg}), status_code

    login_user(user, remember=remember)
    return (
        jsonify(
            {
                "success": True,
                "message": f"Bem-vindo de volta, {user.name}!",
                "user": user.to_dict(),
            }
        ),
        200,
    )


@auth_bp.route("/register", methods=["POST"])
def register():
    """Regista uma nova conta de membro na comunidade Elos."""
    if request.is_json:
        payload = request.get_json(silent=True) or {}
        name = str(payload.get("name") or "")
        username = payload.get("username")
        email = str(payload.get("email") or "")
        headline = payload.get("headline")
        password = str(payload.get("password") or "")
        confirm_password = payload.get("confirm_password")
        if confirm_password is not None and str(confirm_password) != password:
            return jsonify({"success": False, "error": "As senhas não coincidem."}), 400
    else:
        form = RegisterForm()
        if not form.validate_on_submit():
            return jsonify({"success": False, "error": _first_form_error(form)}), 400
        name = str(form.name.data or "")
        username = form.username.data
        email = str(form.email.data or "")
        headline = form.headline.data
        password = str(form.password.data or "")

    user, err = auth_service.register_user(
        name=name,
        email=email,
        password=password,
        username=username,
        headline=headline,
    )
    if err or not user:
        return jsonify({"success": False, "error": err or "Não foi possível criar a conta."}), 400

    login_user(user, remember=True)
    return (
        jsonify(
            {
                "success": True,
                "message": "Conta criada com sucesso! Bem-vindo ao Elos.",
                "user": user.to_dict(),
            }
        ),
        201,
    )


@auth_bp.route("/logout", methods=["GET"])
@login_required
def logout():
    """Encerra a sessão atual e redireciona para o Hub."""
    logout_user()
    flash("Sessão encerrada com sucesso.", "info")
    return redirect(url_for("main.index"))


@auth_bp.route("/profile/edit", methods=["GET"])
@auth_bp.route("/settings/profile", methods=["GET"])
@login_required
def edit_profile_page():
    """Página dedicada para edição de Dados do Perfil e Segurança & Conta."""
    raw_tab = (request.args.get("tab") or "info").strip().lower()
    active_tab = "security" if raw_tab == "security" else "info"
    return render_template("edit_profile.html", active_profile_tab=active_tab)


@auth_bp.route("/profile/update", methods=["POST"])
@api_login_required
def update_profile():
    """Atualiza perfil técnico, privacidade de conta e avatar local do utilizador."""
    profile_image_file = None

    if request.is_json:
        payload = request.get_json(silent=True) or {}
        data: Dict[str, Any] = dict(payload)
        if "is_private_account" in data:
            data["is_private_account"] = _as_bool(data["is_private_account"], default=False)
    else:
        form = ProfileForm()
        if not form.validate_on_submit():
            return jsonify({"success": False, "error": _first_form_error(form)}), 400

        data = {"name": form.name.data}
        optional_fields = (
            ("username", form.username.data),
            ("headline", form.headline.data),
            ("bio", form.bio.data),
            ("tech_stack", form.tech_stack.data),
            ("location", form.location.data),
            ("github_url", form.github_url.data),
            ("linkedin_url", form.linkedin_url.data),
            ("website_url", form.website_url.data),
            ("birthday_day", form.birthday_day.data),
            ("birthday_month", form.birthday_month.data),
        )
        for field_name, field_val in optional_fields:
            if field_name in request.form:
                data[field_name] = field_val

        if "is_private_account" in request.form:
            data["is_private_account"] = _as_bool(request.form.get("is_private_account"), default=False)
        elif any(k in request.form for k in ("headline", "bio", "tech_stack", "location")):
            data["is_private_account"] = False

        profile_image_file = request.files.get("profile_image")

    ok, msg = user_service.update_profile(
        current_user,
        data,
        profile_image_file=profile_image_file,
    )
    if not ok:
        return jsonify({"success": False, "error": msg}), 400

    return (
        jsonify(
            {
                "success": True,
                "message": msg,
                "name": current_user.name,
                "username": current_user.username,
                "profile_image": current_user.profile_image,
                "user": current_user.to_dict(),
            }
        ),
        200,
    )


@auth_bp.route("/profile/password", methods=["POST"])
@api_login_required
def change_password():
    """Altera a senha do utilizador autenticado."""
    if request.is_json:
        payload = request.get_json(silent=True) or {}
        current_pw = str(payload.get("current_password") or "")
        new_pw = str(payload.get("new_password") or "")
        confirm_pw = payload.get("confirm_password")
        if confirm_pw is not None and str(confirm_pw) != new_pw:
            return jsonify({"success": False, "error": "As senhas não coincidem."}), 400
    else:
        form = ChangePasswordForm()
        if not form.validate_on_submit():
            return jsonify({"success": False, "error": _first_form_error(form)}), 400
        current_pw = str(form.current_password.data or "")
        new_pw = str(form.new_password.data or "")

    ok, msg = auth_service.change_password(current_user, current_pw, new_pw)
    if not ok:
        return jsonify({"success": False, "error": msg}), 400

    return jsonify({"success": True, "message": msg}), 200


@auth_bp.route("/profile/delete", methods=["POST"])
@api_login_required
def delete_account():
    """Elimina permanentemente a conta do utilizador autenticado e encerra a sessão."""
    payload = request.get_json(silent=True) or {}
    supplied_password = str(
        payload.get("password") if "password" in payload else request.form.get("password", "")
    ).strip()
    if supplied_password and not current_user.check_password(supplied_password):
        return jsonify({"success": False, "error": "Senha de confirmação incorreta."}), 400

    ok, msg = user_service.delete_account(current_user)
    if not ok:
        return jsonify({"success": False, "error": msg}), 400

    logout_user()
    return jsonify({"success": True, "message": msg}), 200
