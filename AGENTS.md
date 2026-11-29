# AGENTS.md — Elos Architecture & Engineering Guide

Guia canónico para contribuidores e agentes autónomos no repositório **Elos** (plataforma self-hosted de comunidade dev, partilha tecnológica e espaços de celebração).

---

## 1. Snapshot do Projeto

- **Produto**: **Elos** — rede self-hosted para devs e profissionais de tecnologia combinando espaços interativos de celebração (wizard de 4 passos + terminal dev + mural de felicitações) com feed técnico, grafo social (seguidores / contas privadas) e notificações.
- **Stack**: Python 3.10+ (`3.11`/`3.12`), Flask 3 (`create_app` factory em `app/__init__.py`), SQLAlchemy 2 + Flask-Migrate (`Alembic`), Flask-Login, Flask-WTF CSRF, Flask-Cors, Pillow, Gunicorn (`gthread`), Vanilla CSS3 + ES6+ JS modular, PostgreSQL (produção self-hosted) / SQLite (desenvolvimento e testes).

---

## 2. Comandos Essenciais

```bash
# Lint (Ruff)
venv/bin/ruff check .

# Pipeline completo de CI (Ruff + Pytest + Coverage)
venv/bin/python scripts/run_tests.py --ci

# Suítes específicas
venv/bin/python scripts/run_tests.py --suite unit
venv/bin/python scripts/run_tests.py --suite integration
venv/bin/python scripts/run_tests.py --suite e2e

# Servidor local
venv/bin/python run.py

# CLI Flask
FLASK_APP=wsgi.py venv/bin/flask db upgrade
FLASK_APP=wsgi.py venv/bin/flask init-db
FLASK_APP=wsgi.py venv/bin/flask check-users
```

---

## 3. Invariantes Arquiteturais Não Negociáveis

1. **Separação Estrita de Camadas**:
   - **Blueprints (`app/blueprints/`)**: apenas parsing HTTP/WTForms/JSON, decoradores de auth/RBAC, códigos HTTP e formatação de resposta. Toda regra de negócio vive em `app/services/`.
   - **Services (`app/services/`)**: classes OOP com tipagem, singletons exportados em `app/services/__init__.py`, sanitização via `app/utils/sanitizer.py` e `try ... except SQLAlchemyError: db.session.rollback()`.
   - **Models (`app/models/`)**: esquemas SQLAlchemy herdando `TimeStampedModel`, com naming convention e `to_dict()`.
2. **100% Self-Hosted (Zero Vendor Lock-In)**:
   - Uploads residem exclusivamente no disco local (`app/static/uploads/`) via `storage_service` com validação de extensão, tamanho, integridade Pillow e proteção contra path traversal. Não reintroduzir GCS, Render ou scripts de PaaS proprietários.
3. **Controlo de Privacidade & Multi-Sessão**:
   - Espaços de celebração respeitam `public`, `followers` e `private` + `invite_token` (comparação via `secrets.compare_digest`). Nunca expor `invite_token` a não-proprietários.
   - Publicações `DevPost` respeitam `public` e `followers` tanto no feed como na pesquisa global (`/api/search`), comentários, reações e favoritos.
   - Contas com `is_private_account=True` exigem aprovação de seguimento (`pending` -> `accepted`) antes de desbloquear conteúdos `followers`.
4. **Segurança & XSS**:
   - CSRF ativo globalmente (`X-CSRFToken` via `<meta name="csrf-token">`).
   - Todo texto livre é sanitizado em escrita e escapado em renderização (Jinja2 autoescaping + `escapeHtml` em JS). Snippets de código permanecem íntegros no banco e são sempre renderizados escapados como texto literal.
5. **Identidade Visual & Idioma**:
   - Preservar integralmente a paleta Elos (`#f4f6fa`, `#ffffff`, `#1e293b`, `#ff4d8d`, `#0f172a` + `#ff758c`/`#38bdf8`), fontes (`Plus Jakarta Sans` + `Fira Code`) e assets (`elos_logo.png`, `favicon.ico`, `mockup_aniversario.png`).
   - Toda a interface e mensagens para utilizadores permanecem em **Português**.
