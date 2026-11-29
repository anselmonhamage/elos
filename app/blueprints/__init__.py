"""Registo centralizado dos blueprints HTTP do Elos."""

from __future__ import annotations

from flask import Flask


def register_blueprints(app: Flask) -> None:
    """Regista todos os 8 blueprints HTTP na aplicação Flask."""
    from app.blueprints.admin import admin_bp
    from app.blueprints.api import api_bp
    from app.blueprints.auth import auth_bp
    from app.blueprints.community import community_bp
    from app.blueprints.main import main_bp
    from app.blueprints.notifications import notifications_bp
    from app.blueprints.social import social_bp
    from app.blueprints.spaces import spaces_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(spaces_bp)
    app.register_blueprint(social_bp)
    app.register_blueprint(community_bp)
    app.register_blueprint(notifications_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(admin_bp)
