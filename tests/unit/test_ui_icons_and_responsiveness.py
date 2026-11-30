"""Testes unitários de integridade visual: ícones SVG (zero emojis) e CSS responsivo."""

from __future__ import annotations

import re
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
        ".ui-icon",
        ".profile-cover-banner",
        ".profile-avatar-overlap",
        ".profile-tabs-bar",
        ".tab-count-pill",
        ".directory-search-form",
        "flex: 0 0 100%;",
        "grid-template-columns: minmax(0, 1fr);",
        ".step-nav-footer",
        ".quick-composer-card",
        ".space-context-right",
        "@media (hover: none), (pointer: coarse)",
        "@media (max-width: 1120px)",
        "@media (max-width: 960px)",
        "@media (max-width: 768px)",
        "@media (max-width: 640px)",
        "@media (max-width: 540px)",
        "border-radius: 20px 20px 0 0;",
    ]
    for marker in expected_contracts:
        assert marker in css, f"Regra responsiva ausente no CSS: {marker}"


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
