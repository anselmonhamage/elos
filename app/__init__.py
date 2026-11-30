"""Pacote principal da aplicação Elos (App Factory, Logging, CLI e Error Handling)."""

from __future__ import annotations

import logging
import logging.handlers
import os
from datetime import date
from typing import Any, Dict, Optional

import click
from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_login import LoginManager, current_user
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import MetaData
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.exceptions import HTTPException

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

db = SQLAlchemy(metadata=MetaData(naming_convention=NAMING_CONVENTION))
migrate = Migrate()
csrf = CSRFProtect()
login_manager = LoginManager()
cors = CORS()


class ColoredFormatter(logging.Formatter):
    """Formatter colorido para console de desenvolvimento."""

    GREY = "\x1b[38;20m"
    BLUE = "\x1b[34;20m"
    GREEN = "\x1b[32;20m"
    YELLOW = "\x1b[33;20m"
    RED = "\x1b[31;20m"
    BOLD_RED = "\x1b[31;1m"
    CYAN = "\x1b[36;20m"
    RESET = "\x1b[0m"

    FORMATS = {
        logging.DEBUG: f"{GREY}%(asctime)s{RESET} {BLUE}[DEBUG]{RESET} {CYAN}%(module)s (%(funcName)s:%(lineno)d){RESET}: %(message)s",
        logging.INFO: f"{GREY}%(asctime)s{RESET} {GREEN}[INFO]{RESET} {CYAN}%(module)s (%(funcName)s:%(lineno)d){RESET}: %(message)s",
        logging.WARNING: f"{GREY}%(asctime)s{RESET} {YELLOW}[WARNING]{RESET} {CYAN}%(module)s (%(funcName)s:%(lineno)d){RESET}: %(message)s",
        logging.ERROR: f"{GREY}%(asctime)s{RESET} {RED}[ERROR]{RESET} {CYAN}%(module)s (%(funcName)s:%(lineno)d){RESET}: %(message)s",
        logging.CRITICAL: f"{GREY}%(asctime)s{RESET} {BOLD_RED}[CRITICAL]{RESET} {CYAN}%(module)s (%(funcName)s:%(lineno)d){RESET}: %(message)s",
    }

    def __init__(self, datefmt: str = "%Y-%m-%d %H:%M:%S") -> None:
        super().__init__(datefmt=datefmt)

    def format(self, record: logging.LogRecord) -> str:
        log_fmt = self.FORMATS.get(record.levelno)
        formatter = logging.Formatter(log_fmt, datefmt=self.datefmt)
        return formatter.format(record)


def configure_logging(app: Flask) -> None:
    """Configura logging rotativo em ficheiro + saída colorida em console."""
    try:
        import colorama

        colorama.just_fix_windows_console()
    except ImportError:
        pass

    file_formatter = logging.Formatter(
        "[%(asctime)s] %(levelname)s in %(module)s (%(funcName)s:%(lineno)d): %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    console_formatter = ColoredFormatter(datefmt="%Y-%m-%d %H:%M:%S")

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG if app.debug else logging.INFO)

    if not app.config.get("TESTING"):
        if not any(getattr(h, "_elos_file", False) for h in root_logger.handlers):
            log_dir = os.path.join(app.root_path, "..", "logs")
            log_file = os.path.join(log_dir, "elos.log")
            try:
                os.makedirs(log_dir, exist_ok=True)
                file_handler = logging.handlers.RotatingFileHandler(
                    log_file,
                    maxBytes=5 * 1024 * 1024,
                    backupCount=3,
                    encoding="utf-8",
                )
                file_handler.setLevel(logging.INFO)
                file_handler.setFormatter(file_formatter)
                file_handler._elos_file = True  # type: ignore[attr-defined]
                root_logger.addHandler(file_handler)
            except OSError as exc:
                app.logger.warning("Log em ficheiro desativado (%s)", exc)

    if not any(getattr(h, "_elos_console", False) for h in root_logger.handlers):
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.DEBUG if app.debug else logging.WARNING)
        console_handler.setFormatter(console_formatter)
        console_handler._elos_console = True  # type: ignore[attr-defined]
        root_logger.addHandler(console_handler)


def seed_initial_data() -> None:
    """Semeia papéis RBAC, configurações globais, admin inicial e espaço de celebração de destaque."""
    from app.models import (
        AppSetting,
        CelebrationSpace,
        Role,
        TerminalCommand,
        User,
        UserRole,
    )

    roles_data = [
        {"name": "Administrador", "slug": "admin"},
        {"name": "Escritor", "slug": "writer"},
        {"name": "Membro", "slug": "user"},
    ]
    for r_data in roles_data:
        if not Role.query.filter_by(slug=r_data["slug"]).first():
            db.session.add(Role(name=r_data["name"], slug=r_data["slug"]))
    db.session.commit()

    if not AppSetting.query.filter_by(key="global_terminal_enabled").first():
        db.session.add(AppSetting(key="global_terminal_enabled", value="true"))
        db.session.commit()

    admin_name = os.environ.get("ADMIN_NAME", "Administrador Principal")
    admin_username = os.environ.get("ADMIN_USERNAME", "admin").strip().lower()
    admin_email = os.environ.get("ADMIN_EMAIL", "admin@elos.dev").strip().lower()
    admin_password = os.environ.get("ADMIN_PASSWORD", "AdminPass123!")

    admin_user = User.query.filter_by(email=admin_email).first()
    if not admin_user and admin_email and admin_password:
        admin_user = User(
            name=admin_name,
            username=admin_username,
            email=admin_email,
            headline="Maintainer & Engenheiro de Software · Elos",
            bio="Mantendo a comunidade Elos conectada entre celebrações, código limpo e partilha de conhecimento.",
            tech_stack="Python,Flask,PostgreSQL,Docker,Linux",
            location="Comunidade Dev",
        )
        admin_user.set_password(admin_password)
        db.session.add(admin_user)
        db.session.commit()

        admin_role = Role.query.filter_by(slug="admin").first()
        if admin_role:
            db.session.add(UserRole(user_id=admin_user.id, role_id=admin_role.id))
            db.session.commit()

    if admin_user and not CelebrationSpace.query.filter_by(slug="celebracao-comunidade-elos").first():
        default_poetic = (
            "Muitos enxergam no código apenas sintaxe e comandos. Mas na comunidade tech vemos a capacidade "
            "de transformar problemas em soluções elegantes e ideias em realidades brilhantes.\n\n"
            "Se a vida fosse um repositório, o commit principal seria a colaboração, a gentileza e a paixão "
            "por construir juntos. Cada celebração aqui eterniza marcos, aniversários, deploys e pessoas incríveis.\n\n"
            "Que cada novo ciclo seja um Deploy Perfeito: sem exceções não tratadas, com latência zero para "
            "boas memórias e alta disponibilidade para todos os seus sonhos!"
        )
        space = CelebrationSpace(
            owner_id=admin_user.id,
            slug="celebracao-comunidade-elos",
            title="Celebração da Comunidade Elos",
            subtitle="Espaço oficial de boas-vindas, homenagens públicas e celebrações entre devs.",
            occasion_type="tribute",
            event_date=date.today(),
            visibility="public",
            who_can_wish="authenticated",
            welcome_title="Bem-vindo ao Elos Dev Community",
            welcome_content=(
                "Um espaço criado para devs e profissionais de tecnologia celebrarem marcos, "
                "compartilharem conhecimento técnico e enviarem felicitações memoráveis para a sua rede."
            ),
            image_filename="mockup_aniversario.png",
            special_title="As Palavras Mais Lindas em Produção",
            special_content=default_poetic,
            terminal_enabled=True,
            is_featured=True,
        )
        db.session.add(space)
        db.session.commit()

        default_cmds = {
            "help": (
                "Comandos disponíveis:\n"
                "  - poetry       : Lê a mensagem especial desta celebração\n"
                "  - whoami       : Exibe o perfil do anfitrião\n"
                "  - stack        : Lista a stack tecnológica do anfitrião\n"
                "  - stats        : Estatísticas deste espaço de celebração\n"
                "  - git log      : Exibe o histórico de commits da jornada\n"
                "  - status       : Verifica a saúde do sistema\n"
                "  - secret       : Ativa o modo de celebração com confetes\n"
                "  - list         : Lista todos os comandos cadastrados\n"
                "  - clear        : Limpa a tela do terminal"
            ),
            "git log": "HEAD -> main: [COMMIT] Celebrando conquistas, deploys estáveis e amizades na comunidade tech.",
            "status": "HTTP 200 OK - Elos: Ativo | Comunidade: Conectada | Uptime: 100%",
            "secret": "Modo de comemoração ativado! Deploy de boas energias concluído!",
        }
        for cmd_name, cmd_resp in default_cmds.items():
            db.session.add(TerminalCommand(space_id=space.id, command=cmd_name, response=cmd_resp))
        db.session.commit()


def create_app(config_object: str = "config", test_config: Optional[Dict[str, Any]] = None) -> Flask:
    """Factory principal da aplicação Flask Elos."""
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config.from_object(config_object)

    app.config["UPLOAD_FOLDER"] = os.path.join(app.root_path, "static", "uploads")
    app.config.setdefault("MAX_CONTENT_LENGTH", 16 * 1024 * 1024)
    app.config.setdefault("MAX_IMAGE_SIZE_MB", 10)
    app.config.setdefault("WTF_CSRF_HEADERS", ["X-CSRFToken", "X-CSRF-Token"])
    app.config.setdefault("WTF_CSRF_TIME_LIMIT", 3600)

    if test_config:
        app.config.update(test_config)

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    configure_logging(app)

    db.init_app(app)
    migrate.init_app(app, db, render_as_batch=True)
    csrf.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "main.index"
    login_manager.login_message = "Por favor, faça login para aceder a esta área."
    login_manager.login_message_category = "warning"

    cors.init_app(
        app,
        resources={
            r"/api/*": {
                "origins": app.config.get("CORS_ORIGINS", ["http://localhost:5000", "http://127.0.0.1:5000"]),
                "methods": ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
                "allow_headers": ["Content-Type", "X-CSRFToken", "X-CSRF-Token"],
                "supports_credentials": True,
            }
        },
    )

    from app import models  # noqa: F401
    from app.blueprints import register_blueprints

    register_blueprints(app)

    @login_manager.user_loader
    def load_user(user_id: str):
        try:
            return db.session.get(models.User, int(user_id))
        except (TypeError, ValueError):
            return None

    @app.before_request
    def sync_request_language() -> None:
        from flask import session as flask_session

        from app.utils.i18n import normalize_language

        explicit_lang = normalize_language(request.args.get("lang"))
        if explicit_lang:
            flask_session["lang"] = explicit_lang

    @app.context_processor
    def inject_global_template_context() -> Dict[str, Any]:
        from app.forms import CelebrationSpaceForm, DevPostForm, LoginForm, ProfileForm, RegisterForm
        from app.utils.i18n import (
            LANGUAGE_META,
            SUPPORTED_LANGUAGES,
            get_js_translations,
            resolve_language,
            translate,
        )

        active_lang = resolve_language()
        lang_meta = LANGUAGE_META.get(active_lang, LANGUAGE_META["pt"])

        unread_count = 0
        pending_follow_requests = 0
        profile_form = None
        if current_user.is_authenticated:
            unread_count = models.Notification.query.filter_by(
                recipient_id=current_user.id, is_read=False
            ).count()
            pending_follow_requests = models.Follow.query.filter_by(
                followed_id=current_user.id, status="pending"
            ).count()
            profile_form = ProfileForm(
                name=current_user.name,
                username=current_user.username,
                headline=current_user.headline or "",
                bio=current_user.bio or "",
                tech_stack=current_user.tech_stack or "",
                location=current_user.location or "",
                github_url=current_user.github_url or "",
                linkedin_url=current_user.linkedin_url or "",
                website_url=current_user.website_url or "",
                birthday_day=current_user.birthday_day,
                birthday_month=current_user.birthday_month,
                is_private_account=current_user.is_private_account,
            )

        term_setting = models.AppSetting.query.filter_by(key="global_terminal_enabled").first()
        global_terminal_enabled = (term_setting.value == "true") if term_setting else True

        return {
            "t": lambda key, **kwargs: translate(key, lang=active_lang, **kwargs),
            "current_lang": active_lang,
            "current_html_lang": lang_meta["html_lang"],
            "supported_languages": [LANGUAGE_META[code] for code in SUPPORTED_LANGUAGES],
            "js_i18n_translations": get_js_translations(active_lang),
            "login_form": LoginForm(),
            "register_form": RegisterForm(),
            "profile_form": profile_form or ProfileForm(),
            "create_space_form": CelebrationSpaceForm(),
            "create_post_form": DevPostForm(),
            "unread_notifications_count": unread_count,
            "pending_follow_requests_count": pending_follow_requests,
            "global_terminal_enabled": global_terminal_enabled,
        }

    @app.cli.command("init-db")
    def init_db_command() -> None:
        """Cria tabelas (se ausentes), papéis RBAC, admin inicial e espaço de destaque."""
        db.create_all()
        seed_initial_data()
        click.echo("[INIT-DB] Base de dados e dados iniciais do Elos configurados com sucesso!")

    @app.cli.command("check-users")
    def check_users_command() -> None:
        """Lista os utilizadores e papéis cadastrados para diagnóstico local."""
        try:
            users = models.User.query.order_by(models.User.id.asc()).all()
            click.echo(f"Total de utilizadores: {len(users)}")
            for u in users:
                roles = [r.slug for r in u.roles]
                click.echo(f"- ID={u.id} | @{u.username} | {u.name} | {u.email} | roles={roles}")
        except SQLAlchemyError as exc:
            db.session.rollback()
            click.echo(f"Erro ao consultar utilizadores: {exc}")

    @app.errorhandler(Exception)
    def handle_error(error: Exception):
        if isinstance(error, HTTPException):
            is_json = (
                request.is_json
                or request.path.startswith("/api/")
                or request.path.startswith("/admin/api/")
            )
            if is_json:
                return jsonify({"success": False, "error": error.description}), error.code
            return error

        if isinstance(error, SQLAlchemyError):
            db.session.rollback()
            app.logger.error("Erro de base de dados: %s", error)
            user_msg = "Instabilidade temporária na base de dados. A operação foi revertida com segurança."
        else:
            app.logger.exception("Erro interno não tratado: %s", error)
            user_msg = "Ocorreu um erro interno inesperado. Por favor, tente novamente."

        is_json_endpoint = (
            request.is_json
            or request.path.startswith("/api/")
            or request.path.startswith("/admin/")
            or request.path.startswith("/spaces/")
            or request.path.startswith("/profile/")
            or request.path in ("/login", "/register")
        )
        if is_json_endpoint:
            return jsonify({"success": False, "error": user_msg}), 500
        raise error

    return app
