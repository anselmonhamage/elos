"""Decoradores RBAC e de autenticação para rotas HTML e API JSON."""

from __future__ import annotations

from functools import wraps
from typing import Callable, Iterable, Union

from flask import flash, jsonify, redirect, request, url_for
from flask_login import current_user


def _wants_json_response() -> bool:
    return (
        request.is_json
        or request.path.startswith("/api/")
        or request.path.startswith("/admin/api/")
        or request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or "application/json" in request.headers.get("Accept", "")
    )


def api_login_required(fn: Callable) -> Callable:
    """Garante sessão autenticada devolvendo 401 JSON em chamadas de API."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            if _wants_json_response() or request.method != "GET":
                return jsonify({"success": False, "error": "Faça login para realizar esta ação."}), 401
            flash("Por favor, faça login para continuar.", "warning")
            return redirect(url_for("main.index"))
        return fn(*args, **kwargs)

    return wrapper


def auth_role(role: Union[str, Iterable[str]]) -> Callable:
    """Restringe acesso com base nos papéis RBAC do utilizador."""

    def wrapper(fn: Callable) -> Callable:
        @wraps(fn)
        def decorator(*args, **kwargs):
            if not current_user.is_authenticated:
                if _wants_json_response() or request.method != "GET":
                    return jsonify({"success": False, "error": "Autenticação obrigatória."}), 401
                flash("Por favor, faça login para aceder a esta área.", "warning")
                return redirect(url_for("main.index"))

            roles = [role] if isinstance(role, str) else list(role)
            if all(not current_user.has_role(r) for r in roles):
                if _wants_json_response() or request.method != "GET":
                    return (
                        jsonify(
                            {
                                "success": False,
                                "error": f"Acesso negado. Permissão necessária: {', '.join(roles)}.",
                            }
                        ),
                        403,
                    )
                flash("Não tem permissão para aceder a esta página.", "danger")
                return redirect(url_for("main.index"))
            return fn(*args, **kwargs)

        return decorator

    return wrapper
