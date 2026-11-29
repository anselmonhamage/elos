"""Blueprint principal: Hub/Feed, Explorar, Diretório de Celebrações, Guardados e Healthcheck."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from flask import Blueprint, jsonify, render_template, request
from flask_login import current_user, login_required
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app import db
from app.models import OCCASION_TYPES, POST_TYPES
from app.services import celebration_service, community_service, user_service

logger = logging.getLogger(__name__)

main_bp = Blueprint("main", __name__)

_MONTH_NAMES = {
    1: "Jan",
    2: "Fev",
    3: "Mar",
    4: "Abr",
    5: "Mai",
    6: "Jun",
    7: "Jul",
    8: "Ago",
    9: "Set",
    10: "Out",
    11: "Nov",
    12: "Dez",
}


def _parse_page(raw: Optional[str], default: int = 1) -> int:
    try:
        return max(1, int(raw or default))
    except (TypeError, ValueError):
        return default


def _format_upcoming_birthdays(viewer_id: int) -> List[Dict[str, Any]]:
    raw_items = user_service.get_upcoming_birthdays(viewer_id, days_ahead=30)
    enriched: List[Dict[str, Any]] = []
    for item in raw_items:
        copy = dict(item)
        day = copy.get("birthday_day")
        month = copy.get("birthday_month")
        if day and month:
            copy["birthday_label"] = f"{int(day):02d} {_MONTH_NAMES.get(int(month), str(month))}"
        else:
            copy["birthday_label"] = ""
        enriched.append(copy)
    return enriched


def _render_hub(force_tab: Optional[str] = None):
    is_auth = bool(current_user.is_authenticated)
    viewer = current_user if is_auth else None

    if force_tab is not None:
        active_tab = force_tab
    else:
        requested_tab = (request.args.get("tab") or "").strip().lower()
        if requested_tab == "explore":
            active_tab = "explore"
        elif requested_tab == "following" and is_auth:
            active_tab = "following"
        else:
            active_tab = "following" if is_auth else "explore"

    raw_type = (request.args.get("type") or "").strip().lower()
    active_post_type = raw_type if raw_type in POST_TYPES else ""
    active_tag = (request.args.get("tag") or "").strip().lstrip("#").lower()
    search_query = (request.args.get("q") or "").strip()
    page = _parse_page(request.args.get("page"), 1)

    featured_obj = celebration_service.get_featured_or_default_space()
    featured_space = featured_obj.to_dict(include_invite=False) if featured_obj else None

    spaces_scope = "following" if (active_tab == "following" and is_auth) else "explore"
    spaces_page = celebration_service.list_visible_spaces(
        viewer,
        scope=spaces_scope,
        page=1,
        per_page=6,
    )
    if spaces_scope == "following" and not spaces_page["items"]:
        spaces_page = celebration_service.list_visible_spaces(
            viewer,
            scope="explore",
            page=1,
            per_page=6,
        )
    visible_spaces = [sp.to_dict(include_invite=False) for sp in spaces_page["items"]]

    posts_result = community_service.list_feed(
        viewer,
        scope=active_tab,
        post_type=active_post_type or None,
        tag=active_tag or None,
        search=search_query or None,
        page=page,
        per_page=15,
    )

    trending_tags = community_service.get_trending_tags(limit=10)
    viewer_id = current_user.id if is_auth else None
    suggested_devs = user_service.get_suggested_devs(viewer_id, limit=6)
    upcoming_birthdays = _format_upcoming_birthdays(current_user.id) if is_auth else []

    return render_template(
        "index.html",
        active_tab=active_tab,
        featured_space=featured_space,
        visible_spaces=visible_spaces,
        posts=posts_result["items"],
        posts_pagination=posts_result,
        active_post_type=active_post_type,
        active_tag=active_tag,
        search_query=search_query,
        trending_tags=trending_tags,
        suggested_devs=suggested_devs,
        upcoming_birthdays=upcoming_birthdays,
    )


@main_bp.route("/", methods=["GET"])
def index():
    """Hub principal da comunidade Dev & Celebrações."""
    return _render_hub(force_tab=None)


@main_bp.route("/explore", methods=["GET"])
@main_bp.route("/community", methods=["GET"])
def explore():
    """Feed público de descoberta da comunidade Dev."""
    return _render_hub(force_tab="explore")


@main_bp.route("/spaces", methods=["GET"])
def spaces_directory():
    """Diretório filtrável de Espaços de Celebração."""
    is_auth = bool(current_user.is_authenticated)
    viewer = current_user if is_auth else None

    raw_scope = (request.args.get("scope") or "explore").strip().lower()
    if raw_scope not in ("explore", "following", "mine"):
        active_scope = "explore"
    elif raw_scope in ("following", "mine") and not is_auth:
        active_scope = "explore"
    else:
        active_scope = raw_scope

    raw_occasion = (request.args.get("occasion") or "").strip().lower()
    active_occasion = raw_occasion if raw_occasion in OCCASION_TYPES else ""
    search_query = (request.args.get("q") or "").strip()
    page = _parse_page(request.args.get("page"), 1)

    result = celebration_service.list_visible_spaces(
        viewer,
        scope=active_scope,
        occasion_type=active_occasion or None,
        search=search_query or None,
        page=page,
        per_page=12,
    )
    spaces = [sp.to_dict(include_invite=False) for sp in result["items"]]

    return render_template(
        "spaces.html",
        spaces=spaces,
        pagination=result,
        active_scope=active_scope,
        active_occasion=active_occasion,
        search_query=search_query,
    )


@main_bp.route("/bookmarks", methods=["GET"])
@login_required
def bookmarks():
    """Lista de publicações técnicas guardadas pelo membro autenticado."""
    page = _parse_page(request.args.get("page"), 1)
    result = community_service.list_feed(
        current_user,
        scope="bookmarks",
        bookmarked_only=True,
        page=page,
        per_page=15,
    )
    return render_template(
        "bookmarks.html",
        posts=result["items"],
        pagination=result,
    )


@main_bp.route("/health", methods=["GET"])
def health():
    """Healthcheck operacional validando conectividade com a base de dados."""
    try:
        db.session.execute(text("SELECT 1"))
        return jsonify({"status": "ok", "service": "elos", "database": "ok"}), 200
    except SQLAlchemyError as exc:
        db.session.rollback()
        logger.warning("Falha no healthcheck da base de dados: %s", exc)
        return jsonify({"status": "degraded", "service": "elos", "database": "error"}), 503
