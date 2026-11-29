# Elos

Plataforma **100% self-hosted** de comunicação, partilha técnica e espaços interativos de celebração para desenvolvedores e profissionais de tecnologia.

O Elos preserva o seu *core business* de **felicitações públicas** (com galeria estilo Instagram, mensagem especial, terminal interativo dev e mural de recados), evoluindo para uma rede multi-utilizador onde cada pessoa pode criar as suas próprias sessões de celebração e partilhas técnicas com controlo de privacidade por **seguidores** ou **link secreto de convite**.

---

## Principais Funcionalidades

- **Espaços de Celebração Multi-Utilizador (Wizard de 4 Passos)**:
  - **Passo 1 — Boas-vindas & Galeria**: carrossel horizontal com contador `1/N`, ajuste visual (`contain` / `cover` / `scale-down`), zoom preview e armazenamento local validado com Pillow.
  - **Passo 2 — Mensagem Especial**: dedicatória editável com cópia rápida, abraço virtual e confetes.
  - **Passo 3 — Terminal Interativo Dev**: comandos integrados (`help`, `poetry`, `whoami`, `stack`, `stats`, `celebrations`, `git log`, `status`, `secret`, `list`, `clear`) + comandos personalizados por espaço.
  - **Passo 4 — Mural de Felicitações**: scroll horizontal com reações dev (`❤️ 🎉 🚀 🔥 💻`), snippets de código opcionais, respostas em thread e fixação de recados.
- **Privacidade & Múltiplas Sessões por Grafo Social**:
  - **Público (`public`)**: visível no Explorar e para toda a comunidade.
  - **Apenas Seguidores (`followers`)**: restrito ao anfitrião e aos seguidores aceitos.
  - **Privado (`private`)**: acessível apenas ao anfitrião e a convidados com link secreto (`?invite=<token>`), regenerável a qualquer momento.
  - **Contas Privadas**: pedidos de seguimento (`pending`) com aprovação/recusa direta na central de notificações.
- **Comunidade & Partilha para Devs**:
  - Feed personalizado (**Para Você / Seguindo** vs **Explorar Público**).
  - Publicações por categoria: **Kudos**, **Conquistas**, **Snippets de Código** (com botão *Copiar Código*), **Discussões** e **Releases**.
  - Menções `@username`, tags clicáveis `#tag`, comentários, reações múltiplas e **Guardados (Bookmarks)**.
  - Perfis de devs (`/@username`) com bio, stack tecnológica, links (GitHub, LinkedIn, Website) e widget de **Aniversariantes da Rede**.
- **Governação & 100% Self-Hosted**:
  - Painel administrativo com KPIs da instância, gestão de papéis RBAC (`Administrador`, `Escritor`, `Membro`), suspensão de contas e controlo global do terminal.
  - Armazenamento de uploads 100% em disco local (`app/static/uploads/`), sem dependência de cloud/PaaS proprietário.

---

## Pré-requisitos

- **Desenvolvimento local**: Python `3.10+` (`3.11` ou `3.12` recomendado) com `venv` e `pip`.
- **Produção Self-Hosted com containers**: Docker e Docker Compose v2 (`docker compose`).
- **Produção Self-Hosted nativa (VPS)**: Python `3.10+`, PostgreSQL `15+`, Gunicorn e proxy reverso (Nginx, Caddy ou Traefik).

---

## Como Executar Localmente (Passo a Passo)

### 1. Clonar o repositório

```bash
git clone https://github.com/anselmonhamage/elos.git
cd elos
```

### 2. Criar e ativar o ambiente virtual

**Linux / macOS:**
```bash
python3 -m venv venv
source venv/bin/activate
```

**Windows (PowerShell):**
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 3. Instalar as dependências

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configurar as variáveis de ambiente (`.env`)

**Linux / macOS:**
```bash
cp .env.example .env
```

**Windows (PowerShell):**
```powershell
Copy-Item .env.example .env
```

Para executar localmente com **SQLite** (zero configuração externa), confirme no seu `.env`:

```env
SECRET_KEY=sua_chave_secreta_local_segura
IS_PRODUCTION=False
FLASK_DEBUG=True
FLASK_HOST=0.0.0.0
FLASK_PORT=5000
SESSION_COOKIE_SECURE=False

ADMIN_NAME=Administrador Principal
ADMIN_USERNAME=admin
ADMIN_EMAIL=admin@elos.dev
ADMIN_PASSWORD=AdminPass123!
```

### 5. Aplicar migrações e criar dados iniciais

**Linux / macOS:**
```bash
export FLASK_APP=wsgi.py
flask db upgrade
flask init-db
```

**Windows (PowerShell):**
```powershell
$env:FLASK_APP="wsgi.py"
flask db upgrade
flask init-db
```

O comando `flask init-db` cria automaticamente:
- Os papéis RBAC (`admin`, `writer`, `user`);
- A conta de administrador configurada no `.env` (padrão: `admin@elos.dev` / `@admin`);
- O espaço de celebração público oficial de destaque (`/celebrations/celebracao-comunidade-elos`).

### 6. Iniciar a aplicação

```bash
python run.py
```

A aplicação estará disponível em **`http://127.0.0.1:5000`**.

#### Principais URLs após iniciar
- **Hub / Feed Principal**: `http://127.0.0.1:5000/`
- **Explorar Público**: `http://127.0.0.1:5000/explore`
- **Diretório de Celebrações**: `http://127.0.0.1:5000/spaces`
- **Celebração de Destaque (Wizard 4 Passos)**: `http://127.0.0.1:5000/celebrations/celebracao-comunidade-elos`
- **Perfil do Admin**: `http://127.0.0.1:5000/@admin`
- **Guardados (Bookmarks)**: `http://127.0.0.1:5000/bookmarks`
- **Healthcheck**: `http://127.0.0.1:5000/health`

> **Dica**: Pode fazer login tanto com o e-mail (`admin@elos.dev`) quanto com o username (`@admin` ou `admin`). Em produção, altere sempre `ADMIN_PASSWORD` e `SECRET_KEY`.

---

## Implantação Self-Hosted em Produção

### Opção A: Docker Compose Completo (App + PostgreSQL 16) — Recomendado

Sobe automaticamente o **PostgreSQL 16** e a aplicação **Elos** com Gunicorn, executa `flask db upgrade` e `flask init-db` no arranque (`entrypoint.sh`) e persiste os dados em volumes locais (`./postgres_data`, `./app/static/uploads` e `./logs`):

1. Configure o `.env` para produção:
   ```bash
   cp .env.example .env
   ```
   Edite o `.env` definindo:
   - `SECRET_KEY` (chave aleatória forte, ex: `python3 -c "import secrets; print(secrets.token_hex(32))"`)
   - `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`
   - `ADMIN_EMAIL` e `ADMIN_PASSWORD` fortes
   - `FLASK_PORT=8000` (ou a porta desejada)
   - `SESSION_COOKIE_SECURE=True` (quando atrás de HTTPS)
   - `CORS_ORIGINS=https://seu-dominio.com`

2. Construa e inicie os serviços:
   ```bash
   docker compose up -d --build
   ```

3. Verifique o estado e os logs:
   ```bash
   docker compose ps
   docker compose logs -f app
   curl http://127.0.0.1:8000/health
   ```

Comandos administrativos úteis no container:
```bash
docker compose exec app flask check-users
docker compose exec app flask db upgrade
docker compose exec app flask init-db
```

### Opção B: Apenas PostgreSQL no Docker + App Python no Host

Útil para testar PostgreSQL localmente mantendo o auto-reload do Flask:

```bash
docker compose up -d postgres
```

No `.env`, ajuste:
```env
IS_PRODUCTION=True
DATABASE_URL=postgresql://elos_user:troque_esta_senha_postgres_segura@127.0.0.1:5432/elos_db
```

Depois execute `export FLASK_APP=wsgi.py && flask db upgrade && flask init-db && python run.py`.

### Opção C: VPS Linux Nativo (Gunicorn + Proxy Reverso)

```bash
source venv/bin/activate
export FLASK_APP=wsgi.py
export IS_PRODUCTION=True
flask db upgrade
flask init-db
gunicorn --config gunicorn.conf.py wsgi:app
```

Aponte o seu proxy reverso (Nginx, Caddy ou Traefik) com HTTPS/TLS para `127.0.0.1:8000` (ou o valor de `FLASK_PORT`) e ative `SESSION_COOKIE_SECURE=True` no `.env`.

---

## Variáveis de Ambiente (`.env`)

| Variável | Obrigatória | Padrão | Descrição |
| :--- | :---: | :--- | :--- |
| `SECRET_KEY` | Sim | `elos-dev-secret...` | Chave secreta para sessões e proteção CSRF |
| `IS_PRODUCTION` | Não | `False` | `False` usa SQLite (`instance/elos.db`); `True` usa PostgreSQL (`DATABASE_URL`) |
| `DATABASE_URL` | Prod | — | String de conexão PostgreSQL (`postgresql://user:pass@host:5432/db`) |
| `FLASK_HOST` | Não | `0.0.0.0` | Endereço de escuta no `run.py` |
| `FLASK_PORT` | Não | `5000` (`8000` no Docker) | Porta HTTP do servidor Flask / Gunicorn |
| `FLASK_DEBUG` | Não | `True` (dev) | Ativa modo debug e reload automático em desenvolvimento |
| `SESSION_COOKIE_SECURE` | Não | Igual a `IS_PRODUCTION` | Define flag `Secure` nos cookies (ative em HTTPS) |
| `ADMIN_NAME` / `ADMIN_USERNAME` / `ADMIN_EMAIL` / `ADMIN_PASSWORD` | Inicialização | `admin@elos.dev` | Credenciais do administrador inicial criado por `flask init-db` |
| `MAX_CONTENT_LENGTH` | Não | `16777216` (16 MB) | Tamanho máximo de payload HTTP |
| `MAX_IMAGE_SIZE_MB` | Não | `10` | Tamanho máximo por imagem enviada à galeria local |
| `ALLOWED_IMAGE_EXTENSIONS` | Não | `jpg,jpeg,png,webp,gif` | Extensões permitidas nos uploads locais |
| `CORS_ORIGINS` | Não | `localhost:5000,8000` | Origens permitidas para `/api/*` (separadas por vírgula) |
| `GUNICORN_WORKERS` / `GUNICORN_THREADS` / `GUNICORN_TIMEOUT` | Não | `2` / `4` / `120` | Parâmetros de concorrência do Gunicorn (`gthread`) |

---

## Testes, Lint e Qualidade de Código

O repositório inclui um executor multiplataforma em [`scripts/run_tests.py`](scripts/run_tests.py):

```bash
# Executar toda a suíte (unit + integration + e2e)
python scripts/run_tests.py

# Reproduzir exatamente o pipeline de CI (Ruff + Pytest + Coverage XML)
python scripts/run_tests.py --ci

# Executar apenas uma camada específica
python scripts/run_tests.py --suite unit
python scripts/run_tests.py --suite integration
python scripts/run_tests.py --suite e2e

# Executar linter diretamente
ruff check .
```

---

## Arquitetura do Projeto

Estruturada em camadas bem definidas (App Factory, serviços OOP e blueprints finos):

```text
elos/
├── app/
│   ├── __init__.py          # create_app() factory, logging rotativo, CLI e error handler global
│   ├── auth/                # Decoradores RBAC (@auth_role, @api_login_required)
│   ├── blueprints/          # Camada HTTP fina (main, auth, spaces, social, community, notifications, api, admin)
│   ├── forms/               # Validação WTForms modularizada
│   ├── models/              # 15 modelos ORM SQLAlchemy com TimeStampedModel e naming convention
│   ├── services/            # Camada de regras de negócio OOP + storage local self-hosted
│   ├── templates/           # Templates Jinja2 (Hub, Wizard 4 passos, Perfil Dev, Modais)
│   ├── static/              # CSS3 Vanilla, ES6+ JS modular, logo/imagens e uploads locais
│   └── utils/               # Sanitização anti-XSS, parsing de env e paginação
├── migrations/              # Migrações Alembic (Flask-Migrate com render_as_batch=True)
├── scripts/
│   └── run_tests.py         # CLI multiplataforma de lint, testes e cobertura
├── tests/
│   ├── conftest.py          # Fixtures isoladas (SQLite em memória + uploads temporários)
│   ├── unit/                # Testes unitários de serviços, utilitários e storage
│   ├── integration/         # Testes de integração HTTP, RBAC e isolamento de privacidade
│   └── e2e/                 # Jornadas completas multi-utilizador, CSRF e CLI
├── config.py                # Configuração via variáveis de ambiente
├── run.py                   # Entrypoint de desenvolvimento
├── wsgi.py                  # Entrypoint WSGI de produção (Gunicorn)
├── gunicorn.conf.py         # Configuração Gunicorn (gthread)
├── Dockerfile               # Imagem Docker self-hosted
├── docker-compose.yml       # Orquestração App + PostgreSQL 16 + volumes locais
├── entrypoint.sh            # Migração automática + init-db + Gunicorn
├── pyproject.toml           # Configuração Pytest, Coverage e Mypy
└── ruff.toml                # Configuração do linter Ruff
```

---

## Resolução Rápida de Problemas

- **Erro `Could not locate a Flask application`**: defina `export FLASK_APP=wsgi.py` (Linux/macOS) ou `$env:FLASK_APP="wsgi.py"` (Windows PowerShell) antes dos comandos `flask ...`.
- **Porta `5000` já em uso**: altere `FLASK_PORT=5050` no `.env` e execute `python run.py` novamente.
- **Reiniciar base de dados SQLite local do zero**: remova `instance/elos.db` e execute novamente `flask db upgrade && flask init-db`.

---

## Licença

Licenciado sob a licença MIT. Consulte [LICENSE](LICENSE).
