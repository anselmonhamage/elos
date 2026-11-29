"""Fixtures partilhadas para testes unitários, de integração e E2E do Elos."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Callable, Optional

import pytest
from PIL import Image

from app import create_app
from app import db as _db
from app.models import (
    AppSetting,
    CelebrationSpace,
    DevPost,
    Follow,
    Role,
    TerminalCommand,
    User,
    UserRole,
)

TESTS_ROOT = Path(__file__).resolve().parent


def pytest_collection_modifyitems(config, items) -> None:
    """Aplica marcadores unit/integration/e2e automaticamente conforme a subpasta."""
    category_markers = {
        "unit": pytest.mark.unit,
        "integration": pytest.mark.integration,
        "e2e": pytest.mark.e2e,
    }
    for item in items:
        try:
            rel_parts = Path(str(item.path)).resolve().relative_to(TESTS_ROOT).parts
        except ValueError:
            continue
        if rel_parts and rel_parts[0] in category_markers:
            marker_name = rel_parts[0]
            if not item.get_closest_marker(marker_name):
                item.add_marker(category_markers[marker_name])


@pytest.fixture
def app(tmp_path):
    """Cria uma instância isolada do Elos com SQLite em memória e pasta temporária de uploads."""
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    application = create_app(
        "config",
        test_config={
            "TESTING": True,
            "DEBUG": False,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "WTF_CSRF_ENABLED": False,
            "SECRET_KEY": "elos-pytest-secret-key",
            "UPLOAD_FOLDER": str(upload_dir),
            "SESSION_COOKIE_SECURE": False,
        },
    )

    with application.app_context():
        from flask import g

        @application.teardown_request
        def _clear_login_user_between_requests(_exc=None):
            g.pop("_login_user", None)

        _db.create_all()
        for slug, name in (
            ("admin", "Administrador"),
            ("writer", "Escritor"),
            ("user", "Membro"),
        ):
            _db.session.add(Role(slug=slug, name=name))
        _db.session.add(AppSetting(key="global_terminal_enabled", value="true"))
        _db.session.commit()

        yield application

        _db.session.remove()
        _db.drop_all()
        _db.engine.dispose()


@pytest.fixture
def db(app):
    """Fornece a instância SQLAlchemy pronta no contexto da aplicação."""
    return _db


@pytest.fixture
def client(app):
    """Cliente HTTP de testes Flask."""
    return app.test_client()


@pytest.fixture
def runner(app):
    """Executor de comandos Flask CLI."""
    return app.test_cli_runner()


@pytest.fixture
def create_user(db) -> Callable[..., User]:
    """Fábrica de utilizadores para testes."""

    def _factory(
        name: str = "Dev Teste",
        email: str = "dev@elos.test",
        password: str = "SenhaSegura123!",
        username: Optional[str] = None,
        role_slug: str = "user",
        is_private_account: bool = False,
        headline: str = "Engenheiro de Software",
        tech_stack: str = "Python,Flask,Docker",
        birthday_month: Optional[int] = None,
        birthday_day: Optional[int] = None,
    ) -> User:
        resolved_username = username or email.split("@")[0].replace(".", "_").lower()
        user = User(
            name=name,
            username=resolved_username,
            email=email.strip().lower(),
            headline=headline,
            tech_stack=tech_stack,
            is_private_account=is_private_account,
            birthday_month=birthday_month,
            birthday_day=birthday_day,
        )
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        role = Role.query.filter_by(slug=role_slug).first()
        if role:
            db.session.add(UserRole(user_id=user.id, role_id=role.id))
            db.session.commit()
        return user

    return _factory


@pytest.fixture
def login_as(client) -> Callable[[str, str], object]:
    """Helper para autenticar um cliente de teste via POST /login."""

    def _login(email_or_username: str, password: str = "SenhaSegura123!"):
        return client.post(
            "/login",
            data={"email": email_or_username, "password": password},
        )

    return _login


@pytest.fixture
def create_follow(db) -> Callable[..., Follow]:
    """Fábrica direta de relação Follow para fixtures rápidas."""

    def _factory(follower: User, followed: User, status: str = "accepted") -> Follow:
        link = Follow(follower_id=follower.id, followed_id=followed.id, status=status)
        db.session.add(link)
        db.session.commit()
        return link

    return _factory


@pytest.fixture
def create_space(db) -> Callable[..., CelebrationSpace]:
    """Fábrica de Espaço de Celebração com comandos padrão do terminal."""

    def _factory(
        owner: User,
        title: str = "Aniversário da Ana",
        slug: Optional[str] = None,
        visibility: str = "public",
        who_can_wish: str = "authenticated",
        occasion_type: str = "birthday",
        is_featured: bool = False,
    ) -> CelebrationSpace:
        from app.utils.sanitizer import slugify

        resolved_slug = slug or f"{slugify(title)}-{owner.id}"
        space = CelebrationSpace(
            owner_id=owner.id,
            slug=resolved_slug,
            title=title,
            subtitle="Celebrando mais um ciclo em produção!",
            occasion_type=occasion_type,
            visibility=visibility,
            who_can_wish=who_can_wish,
            welcome_title=title,
            welcome_content="Sejam bem-vindos à celebração!",
            special_title="Mensagem Especial",
            special_content="Parabéns por mais uma conquista incrível!\n\nQue venham muitos deploys felizes!",
            terminal_enabled=True,
            is_featured=is_featured,
        )
        db.session.add(space)
        db.session.commit()

        for cmd_name, cmd_resp in (
            ("help", "Comandos disponíveis: poetry, git log, status, secret, clear"),
            ("git log", "HEAD -> main: [COMMIT] Celebrando conquistas dev."),
            ("status", "HTTP 200 OK - Celebração ativa!"),
            ("secret", "Modo de comemoração ativado!"),
        ):
            db.session.add(TerminalCommand(space_id=space.id, command=cmd_name, response=cmd_resp))
        db.session.commit()
        return space

    return _factory


@pytest.fixture
def create_post(db) -> Callable[..., DevPost]:
    """Fábrica de DevPost para testes."""

    def _factory(
        author: User,
        title: str = "Deploy da v2.0 sem downtime",
        body: str = "Partilhando como migrámos para self-hosted com Docker Compose.",
        post_type: str = "milestone",
        visibility: str = "public",
        tags: str = "docker,flask,selfhosted",
        code_snippet: Optional[str] = None,
        code_language: Optional[str] = None,
    ) -> DevPost:
        post = DevPost(
            user_id=author.id,
            post_type=post_type,
            title=title,
            body=body,
            tags=tags,
            visibility=visibility,
            code_snippet=code_snippet,
            code_language=code_language,
        )
        db.session.add(post)
        db.session.commit()
        return post

    return _factory


@pytest.fixture
def sample_image_bytes() -> Callable[[str], BytesIO]:
    """Gera bytes válidos de imagem PNG/JPEG em memória para testes de upload."""

    def _make(fmt: str = "PNG") -> BytesIO:
        buf = BytesIO()
        img = Image.new("RGB", (64, 64), color=(255, 77, 141))
        img.save(buf, format=fmt)
        buf.seek(0)
        return buf

    return _make
