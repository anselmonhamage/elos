"""Testes unitários de integridade visual: ícones SVG (zero emojis) e CSS responsivo."""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

from flask.testing import FlaskClient

PROJECT_ROOT = Path(__file__).resolve().parents[2]
TEMPLATES_DIR = PROJECT_ROOT / "app" / "templates"
STATIC_JS_DIR = PROJECT_ROOT / "app" / "static" / "js"
STYLESHEET_PATH = PROJECT_ROOT / "app" / "static" / "css" / "styles.css"

EMOJI_AND_SYMBOL_RE = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F✓✔✕]")
SELF_HOSTED_UI_RE = re.compile(r"self[- ]?hosted", re.IGNORECASE)


def test_frontend_sources_have_zero_unicode_emojis() -> None:
    """Templates Jinja2, módulos JS e CSS não devem conter emojis Unicode nem símbolos crus."""
    scanned_paths = (
        sorted(TEMPLATES_DIR.rglob("*.html"))
        + sorted(STATIC_JS_DIR.rglob("*.js"))
        + [STYLESHEET_PATH]
    )
    assert scanned_paths

    violations: list[str] = []
    for path in scanned_paths:
        content = path.read_text(encoding="utf-8")
        for line_no, line in enumerate(content.splitlines(), start=1):
            matches = EMOJI_AND_SYMBOL_RE.findall(line)
            if matches:
                rel = path.relative_to(PROJECT_ROOT)
                violations.append(f"{rel}:{line_no} -> {matches}")

    assert not violations, f"Encontrados emojis/símbolos inválidos: {violations}"


def test_templates_omit_self_hosted_copy() -> None:
    """Templates da interface não devem exibir referências de hospedagem 'self-hosted'."""
    violations: list[str] = []
    for path in sorted(TEMPLATES_DIR.rglob("*.html")):
        content = path.read_text(encoding="utf-8")
        for line_no, line in enumerate(content.splitlines(), start=1):
            if SELF_HOSTED_UI_RE.search(line):
                rel = path.relative_to(PROJECT_ROOT)
                violations.append(f"{rel}:{line_no} -> {line.strip()}")

    assert not violations, f"Texto 'self-hosted' ainda presente na UI: {violations}"


def test_css_contains_responsive_and_touch_rules() -> None:
    """Stylesheet deve garantir menu mobile no topo, zero overflow, touch controls e bottom-sheet."""
    css = STYLESHEET_PATH.read_text(encoding="utf-8")

    expected_contracts = [
        "overflow-x: clip;",
        "scroll-behavior: auto;",
        "overscroll-behavior-x: contain;",
        "touch-action: pan-x pan-y;",
        "body.modal-open",
        '[data-theme="dark"]',
        ".app-shell",
        ".app-sidebar",
        ".sidebar-scroll-body",
        ".admin-members-list",
        ".admin-member-card",
        ".modal-card-admin",
        ".modal-card-social",
        "overflow: visible;",
        "scrollbar-width: thin;",
        "env(safe-area-inset-bottom",
        ".app-header.app-topbar",
        ".space-compact-header",
        ".space-section-tabs",
        ".header-utility-controls",
        ".lang-dropdown-menu",
        ".hero-explore-btn",
        ".ui-icon",
        ".profile-cover-banner",
        ".profile-avatar-overlap",
        ".profile-tabs-bar",
        ".tab-count-pill",
        ".directory-search-form",
        "grid-template-columns: minmax(0, 1fr);",
        ".quick-composer-card",
        "@media (hover: none), (pointer: coarse)",
        "@media (max-width: 1180px)",
        "@media (max-width: 960px)",
        "@media (max-height: 500px)",
        "@media (max-width: 768px)",
        "@media (max-width: 640px)",
        "@media (max-width: 560px)",
        "@media (max-width: 540px)",
        "border-radius: 20px 20px 0 0;",
        "html.sidebar-collapsed .app-shell",
        "grid-template-columns: 0px minmax(0, 1fr);",
        "max-width: 1440px;",
        ".form-page-container",
        ".form-hero-card",
        ".form-section-card",
        "env(safe-area-inset-top",
    ]
    for marker in expected_contracts:
        assert marker in css, f"Regra responsiva ausente no CSS: {marker}"
    assert "scroll-behavior: smooth;" not in css, (
        "scroll-behavior: smooth global/CSS não deve travar o scroll nativo"
    )
    html_block = css.split("html {", 1)[1].split("}", 1)[0]
    assert "overflow-x: clip;" in html_block
    spaces_block = css.split(".spaces-strip {", 1)[1].split("}", 1)[0]
    assert "overflow: visible;" in spaces_block
    wishes_block = css.split(".wishes-horizontal-scroll {", 1)[1].split("}", 1)[0]
    assert "overflow: visible;" in wishes_block
    admin_modal_tpl = (TEMPLATES_DIR / "modals" / "admin_modal.html").read_text(encoding="utf-8")
    assert "table-scroll-wrap" not in admin_modal_tpl
    assert 'class="admin-members-list"' in admin_modal_tpl


def test_i18n_catalog_parity_and_locale_switching(client: FlaskClient) -> None:
    """Catálogo i18n tem paridade completa entre PT/EN/ES e troca de idioma funciona via API/rota."""
    from app.utils.i18n import SUPPORTED_LANGUAGES, TRANSLATIONS, normalize_language

    base_keys = set(TRANSLATIONS["pt"].keys())
    for lang in SUPPORTED_LANGUAGES:
        assert set(TRANSLATIONS[lang].keys()) == base_keys, f"Chaves faltando em {lang}"

    assert normalize_language("pt-BR") == "pt"
    assert normalize_language("en_US") == "en"
    assert normalize_language("es-ES") == "es"
    assert normalize_language("fr") is None

    # Default PT
    r_pt = client.get("/")
    assert r_pt.status_code == 200
    html_pt = r_pt.get_data(as_text=True)
    assert 'lang="pt-BR"' in html_pt
    assert "Explorar Celebrações" in html_pt
    assert 'id="theme-toggle-btn"' in html_pt
    assert 'id="lang-switcher-btn"' in html_pt
    assert 'id="elos-i18n-data"' in html_pt

    # API rejeita idioma inválido
    r_bad = client.post("/api/preferences/locale", json={"lang": "xx"})
    assert r_bad.status_code == 400

    # API troca para inglês e persiste na sessão/cookie
    r_en_api = client.post("/api/preferences/locale", json={"lang": "en"})
    assert r_en_api.status_code == 200
    assert r_en_api.get_json()["lang"] == "en"

    r_en = client.get("/")
    html_en = r_en.get_data(as_text=True)
    assert 'lang="en"' in html_en
    assert "Explore Celebrations" in html_en

    # Rota GET troca para espanhol e bloqueia open redirect
    r_es_redir = client.get("/set-language/es?next=//evil.example.com")
    assert r_es_redir.status_code == 302
    assert r_es_redir.headers["Location"].endswith("/")

    r_es = client.get("/")
    html_es = r_es.get_data(as_text=True)
    assert 'lang="es"' in html_es
    assert "Explorar Celebraciones" in html_es


def test_rendered_pages_use_svg_icons_without_emojis(
    client: FlaskClient,
    create_user,
    create_space,
    create_post,
    login_as,
) -> None:
    """As rotas principais renderizam ícones SVG `.ui-icon`, zero emojis e zero texto self-hosted."""
    owner = create_user(
        name="Ana Dev",
        email="ana.ui@elos.test",
        username="anadevui",
        birthday_month=5,
        birthday_day=12,
    )
    featured_space = create_space(owner=owner, title="Lançamento Elos UI", is_featured=True)
    create_post(
        author=owner,
        title="Design System SVG",
        body="Componentes vetoriais limpos e layout responsivo para mobile.",
        post_type="milestone",
        tags="css,svg,mobile",
    )

    locked_owner = create_user(name="Beto Privado", email="beto.ui@elos.test", username="betoui")
    locked_space = create_space(
        owner=locked_owner,
        title="Espaço Privado",
        visibility="followers",
    )

    login_as("ana.ui@elos.test")

    route_expectations = [
        ("/", 200),
        ("/explore", 200),
        ("/spaces", 200),
        (f"/celebrations/{featured_space.slug}", 200),
        ("/@anadevui", 200),
        ("/bookmarks", 200),
        (f"/celebrations/{locked_space.slug}", 403),
    ]

    for route, expected_status in route_expectations:
        response = client.get(route)
        assert response.status_code == expected_status, f"Falha ao renderizar {route}"
        html = response.get_data(as_text=True)

        assert not EMOJI_AND_SYMBOL_RE.search(html), f"Emoji detectado em {route}"
        assert not SELF_HOSTED_UI_RE.search(html), f"Texto self-hosted detectado em {route}"
        assert 'class="ui-icon' in html, f"Nenhum ícone SVG .ui-icon em {route}"
        assert html.count("<svg") == html.count("</svg>"), f"Tags SVG desbalanceadas em {route}"


def test_celebration_sidebar_and_terminal_removed(
    client: FlaskClient,
    create_user,
    create_space,
    login_as,
) -> None:
    """Layout usa sidebar lateral sem steps wizard e sem terminal na UI nem IDs duplicados."""
    admin = create_user(
        name="Admin UI",
        email="admin.sidebar@elos.test",
        username="adminui",
        role_slug="admin",
    )
    space = create_space(owner=admin, title="Celebracao Sem Terminal", is_featured=True)

    def _assert_layout_contracts(html: str, is_space_route: bool, authenticated: bool) -> None:
        assert '<aside class="app-sidebar"' in html
        assert 'class="sidebar-scroll-body"' in html
        assert 'class="sidebar-fx-row"' not in html
        assert 'id="confetti-btn"' in html
        assert 'id="audio-toggle-btn"' in html
        assert 'id="sound-btn-text"' in html

        scroll_start = html.index('class="sidebar-scroll-body"')
        footer_start = html.index('class="sidebar-footer"')
        assert scroll_start < html.index('id="confetti-btn"') < footer_start
        assert scroll_start < html.index('id="audio-toggle-btn"') < footer_start

        for removed_marker in (
            "steps-wizard-nav",
            "step-terminal-section",
            'id="terminal-input"',
            "space-terminal-cmds-modal",
            "global-terminal-toggle",
            "celebration-wizard",
            "data-active-step",
            "data-step-target",
            "data-terminal-enabled",
            "step-card",
        ):
            assert removed_marker not in html, f"Elemento removido ainda presente: {removed_marker}"

        ids = re.findall(r'\bid="([^"]+)"', html)
        duplicates = [id_val for id_val, count in Counter(ids).items() if count > 1]
        assert not duplicates, f"IDs duplicados encontrados no HTML: {duplicates}"

        if is_space_route:
            assert 'data-section-target="welcome"' in html
            assert 'data-section-target="message"' in html
            assert 'data-section-target="mural"' in html
            assert 'data-space-section="welcome"' in html
            assert 'data-space-section="message"' in html
            assert 'data-space-section="mural"' in html

        if authenticated:
            assert 'id="create-menu-toggle"' in html
            assert 'id="open-profile-btn"' in html
            assert scroll_start < html.index('id="create-menu-toggle"') < footer_start
            assert 'id="admin-users-tbody" class="admin-members-list"' in html
            assert "table-scroll-wrap" not in html
        else:
            assert 'id="open-login-btn"' in html
            assert 'id="open-register-btn"' in html

    # Visitante
    _assert_layout_contracts(
        client.get("/").get_data(as_text=True),
        is_space_route=False,
        authenticated=False,
    )
    _assert_layout_contracts(
        client.get(f"/celebrations/{space.slug}").get_data(as_text=True),
        is_space_route=True,
        authenticated=False,
    )

    # Admin autenticado (renderiza sidebar completo, modais de edicao, admin modal, etc.)
    login_as("admin.sidebar@elos.test")
    _assert_layout_contracts(
        client.get("/").get_data(as_text=True),
        is_space_route=False,
        authenticated=True,
    )
    _assert_layout_contracts(
        client.get(f"/celebrations/{space.slug}").get_data(as_text=True),
        is_space_route=True,
        authenticated=True,
    )


def test_dedicated_form_pages_and_generalized_copy(
    client: FlaskClient,
    create_user,
    login_as,
) -> None:
    """Páginas de criar publicação/celebração e editar perfil usam layout de página e copy inclusivo."""
    # Visitante é redirecionado para login
    for protected_route in ("/posts/new", "/spaces/new", "/profile/edit", "/settings/profile"):
        resp = client.get(protected_route)
        assert resp.status_code == 302, f"Rota {protected_route} devia exigir autenticação"

    create_user(
        name="Mariana Costa",
        email="mariana.ui@elos.test",
        username="marianacosta",
        headline="Coordenadora de Pessoas",
    )
    login_as("mariana.ui@elos.test")

    forbidden_dev_phrases = (
        "New Dev Post",
        "Nova Partilha Dev",
        "Aniversário Dev",
        "Dev Birthday",
        "Cumpleaños Dev",
        "Devs para Seguir",
        "Devs to Follow",
        "Publicações Dev",
        "Dev Posts",
        "Profissional de Tecnologia",
        "Tech Professional",
        "Comunidade Dev",
        "comunidade@elos.dev",
        "git commit",
        "Criar Conta Dev",
        "Create Dev Account",
    )

    for lang in ("pt", "en", "es"):
        client.post("/api/preferences/locale", json={"lang": lang})

        for route, expected_form_id in (
            ("/posts/new", 'id="create-post-form"'),
            ("/spaces/new", 'id="create-space-form"'),
            ("/profile/edit", 'id="profile-form"'),
            ("/profile/edit?tab=security", 'id="change-password-form"'),
            ("/", 'id="open-create-post-btn"'),
        ):
            r = client.get(route)
            assert r.status_code == 200, f"Falha ao renderizar {route} em {lang}"
            html = r.get_data(as_text=True)

            assert expected_form_id in html
            assert not EMOJI_AND_SYMBOL_RE.search(html), f"Emoji em {route} ({lang})"
            assert html.count("<svg") == html.count("</svg>"), f"SVG desbalanceado em {route} ({lang})"

            ids = re.findall(r'\bid="([^"]+)"', html)
            duplicates = [id_val for id_val, count in Counter(ids).items() if count > 1]
            assert not duplicates, f"IDs duplicados em {route} ({lang}): {duplicates}"

            if route in ("/posts/new", "/spaces/new", "/profile/edit", "/profile/edit?tab=security"):
                assert 'class="profile-hero-card form-hero-card"' in html
                assert 'class="page-container form-page-container"' in html

            assert 'href="/posts/new"' in html
            assert 'href="/spaces/new"' in html
            assert 'href="/profile/edit"' in html

            for phrase in forbidden_dev_phrases:
                assert phrase not in html, f"Texto exclusivo dev '{phrase}' encontrado em {route} ({lang})"

        # Verifica pré-seleção da aba Segurança & Conta via query ?tab=security
        sec_html = client.get("/profile/edit?tab=security").get_data(as_text=True)
        assert 'data-profile-tab="security" role="tab" aria-selected="true"' in sec_html
        assert 'id="profile-tab-security" class="profile-tab-panel "' in sec_html


def test_logo_compact_and_zero_legacy_terminal_or_step_artifacts() -> None:
    """Logo tem margens aparadas e código/modelos não contêm legado de terminal nem steps."""
    from PIL import Image

    from app import models
    from app.models import CelebrationSpace, User

    logo_path = PROJECT_ROOT / "app" / "static" / "images" / "elos_logo.png"
    with Image.open(logo_path) as logo_img:
        width, height = logo_img.size
        bbox = logo_img.getbbox()
    assert width <= 180 and height <= 60, f"Logo com espaço excessivo em volta: {width}x{height}"
    assert bbox is not None and (width - bbox[2]) <= 10 and bbox[0] <= 10

    # Modelos e ficheiros legados removidos
    assert not hasattr(models, "TerminalCommand")
    assert not hasattr(CelebrationSpace, "terminal_enabled")
    assert not hasattr(CelebrationSpace, "terminal_commands")
    assert not hasattr(User, "active_step")

    for removed_file in (
        "app/services/terminal_service.py",
        "app/static/js/modules/terminal.js",
        "app/static/js/modules/wizard.js",
        "app/templates/components/step_terminal.html",
        "app/templates/components/steps_nav.html",
        "app/templates/components/step_welcome.html",
        "app/templates/components/step_special_msg.html",
        "app/templates/components/step_mural.html",
    ):
        assert not (PROJECT_ROOT / removed_file).exists(), f"Ficheiro legado ainda existe: {removed_file}"

    css = STYLESHEET_PATH.read_text(encoding="utf-8")
    for legacy_css in (".steps-wizard-nav", ".step-badge", ".terminal-window", "#terminal-input", ".step-card"):
        assert legacy_css not in css, f"Regra CSS legada ainda presente: {legacy_css}"
    assert ".space-section-panel" in css


