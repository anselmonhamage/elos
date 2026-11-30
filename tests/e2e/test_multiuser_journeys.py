"""Testes End-to-End cobrindo jornadas completas multi-sessão, privacidade, partilha dev e self-hosted."""

from __future__ import annotations

import os
import re
from pathlib import Path

from app import create_app, db
from app.models import CelebrationSpace, User


def _extract_csrf_from_html(html: str) -> str:
    match = re.search(r'<meta\s+name="csrf-token"\s+content="([^"]+)"', html)
    assert match is not None, "Meta tag csrf-token não encontrada no HTML"
    return match.group(1)


def test_e2e_multiuser_follow_gated_celebration_and_invite_lifecycle(
    app,
    sample_image_bytes,
):
    """Jornada completa: conta privada -> espaços (público/seguidores/privado) -> pedido de seguir -> mural -> convite."""
    client_alice = app.test_client()
    client_bruno = app.test_client()

    # 1. Alice regista-se, configura perfil técnico privado e envia avatar local
    res_reg_a = client_alice.post(
        "/register",
        data={
            "name": "Alice Mendes",
            "username": "alice_dev",
            "email": "alice@example.com",
            "headline": "Staff Backend Engineer · Python",
            "password": "Password123!",
            "confirm_password": "Password123!",
        },
    )
    assert res_reg_a.status_code == 201

    res_prof_a = client_alice.post(
        "/profile/update",
        data={
            "name": "Alice Mendes",
            "username": "alice_dev",
            "headline": "Staff Backend Engineer · Python",
            "bio": "Apaixonada por sistemas distribuídos e open-source.",
            "tech_stack": "Python,Flask,PostgreSQL,Docker",
            "location": "Maputo",
            "github_url": "https://github.com/alice_dev",
            "birthday_day": "15",
            "birthday_month": "12",
            "is_private_account": "y",
            "profile_image": (sample_image_bytes("PNG"), "alice_avatar.png"),
        },
        content_type="multipart/form-data",
    )
    assert res_prof_a.status_code == 200
    avatar_url = res_prof_a.get_json()["profile_image"]
    assert avatar_url.startswith("/static/uploads/avatars/")
    avatar_disk_path = Path(app.config["UPLOAD_FOLDER"]) / avatar_url.replace("/static/uploads/", "")
    assert avatar_disk_path.is_file()

    # 2. Alice cria 3 espaços com níveis distintos de privacidade
    res_pub = client_alice.post(
        "/spaces/create",
        json={
            "title": "Lançamento Elos v2 Público",
            "occasion_type": "launch",
            "visibility": "public",
            "who_can_wish": "authenticated",
        },
    )
    assert res_pub.status_code == 201
    pub_slug = res_pub.get_json()["space"]["slug"]

    res_fol = client_alice.post(
        "/spaces/create",
        json={
            "title": "Aniversário da Equipa Backend",
            "occasion_type": "birthday",
            "visibility": "followers",
            "who_can_wish": "followers",
        },
    )
    assert res_fol.status_code == 201
    fol_slug = res_fol.get_json()["space"]["slug"]

    res_priv = client_alice.post(
        "/spaces/create",
        json={
            "title": "Retrospectiva Secreta da Squad",
            "occasion_type": "tribute",
            "visibility": "private",
            "who_can_wish": "authenticated",
        },
    )
    assert res_priv.status_code == 201
    priv_space = res_priv.get_json()["space"]
    priv_slug = priv_space["slug"]
    priv_token = priv_space["invite_token"]
    assert priv_token

    # Alice adiciona imagem à galeria de boas-vindas do espaço de seguidores
    res_welcome = client_alice.post(
        f"/spaces/{fol_slug}/welcome",
        data={
            "title": "Festa Backend 2026",
            "content": "Bem-vindos colegas da equipa!",
            "image_fit": "cover",
            "append_images": "y",
            "images": (sample_image_bytes("PNG"), "team_photo.png"),
        },
        content_type="multipart/form-data",
    )
    assert res_welcome.status_code == 200
    gallery_urls = res_welcome.get_json()["images"]
    assert len(gallery_urls) == 1
    gallery_disk_path = Path(app.config["UPLOAD_FOLDER"]) / gallery_urls[0].replace("/static/uploads/", "")
    assert gallery_disk_path.is_file()

    # 3. Bruno regista-se como visitante externo
    res_reg_b = client_bruno.post(
        "/register",
        data={
            "name": "Bruno Costa",
            "username": "bruno_ops",
            "email": "bruno@example.com",
            "headline": "DevOps & SRE",
            "password": "Password123!",
            "confirm_password": "Password123!",
        },
    )
    assert res_reg_b.status_code == 201

    # Bruno acede ao espaço público, mas é bloqueado no followers e private
    assert client_bruno.get(f"/celebrations/{pub_slug}").status_code == 200
    locked_fol = client_bruno.get(f"/celebrations/{fol_slug}")
    assert locked_fol.status_code == 403
    assert "Apenas Seguidores" in locked_fol.get_data(as_text=True)
    assert client_bruno.get(f"/celebrations/{priv_slug}").status_code == 403

    # Pesquisa global de Bruno não vaza espaços restritos
    search_before = client_bruno.get("/api/search?q=Equipa").get_json()
    assert all(s["slug"] != fol_slug for s in search_before["spaces"])

    # 4. Bruno pede para seguir Alice (conta privada -> status pending)
    alice_id = User.query.filter_by(username="alice_dev").first().id
    res_follow = client_bruno.post(f"/api/social/follow/{alice_id}")
    assert res_follow.status_code == 200
    assert res_follow.get_json()["status"] == "pending"

    # Enquanto pendente, Bruno CONTINUA sem acesso ao espaço de seguidores
    assert client_bruno.get(f"/celebrations/{fol_slug}").status_code == 403

    # 5. Alice abre notificações e aceita o pedido de Bruno
    notifs_alice = client_alice.get("/api/notifications").get_json()
    assert notifs_alice["unread_count"] >= 1
    assert len(notifs_alice["pending_requests"]) == 1
    follow_req_id = notifs_alice["pending_requests"][0]["id"]

    res_accept = client_alice.post(f"/api/social/requests/{follow_req_id}/accept")
    assert res_accept.status_code == 200

    # Bruno recebe notificação de seguimento aceito
    notifs_bruno = client_bruno.get("/api/notifications").get_json()
    assert any(n["notif_type"] == "follow_accepted" for n in notifs_bruno["notifications"])

    # 6. Agora Bruno acede ao espaço de seguidores e publica felicitação com destaque
    assert client_bruno.get(f"/celebrations/{fol_slug}").status_code == 200

    res_wish = client_bruno.post(
        f"/spaces/{fol_slug}/wishes",
        json={
            "author": "Bruno Costa",
            "role": "SRE Partner",
            "message": "Parabéns @alice_dev! Que nunca falte uptime!",
            "code_snippet": "print('<script>safe_code()</script>')",
        },
    )
    assert res_wish.status_code == 201
    wish_id = res_wish.get_json()["wish"]["id"]

    # Bruno reage com foguete e responde; Alice fixa a felicitação
    res_react = client_bruno.post(f"/api/wishes/{wish_id}/react", json={"reaction_type": "rocket"})
    assert res_react.status_code == 200
    assert res_react.get_json()["likes"] == 1
    assert res_react.get_json()["my_reaction"] == "rocket"

    res_pin = client_alice.post(f"/spaces/{fol_slug}/wishes/{wish_id}/pin")
    assert res_pin.status_code == 200
    assert res_pin.get_json()["is_pinned"] is True

    res_reply = client_alice.post(f"/spaces/{fol_slug}/wishes/{wish_id}/reply", json={"content": "Muito obrigada Bruno!"})
    assert res_reply.status_code == 201

    # HTML renderiza o snippet escapado (nunca script executável!)
    space_html = client_bruno.get(f"/celebrations/{fol_slug}").get_data(as_text=True)
    assert "&lt;script&gt;safe_code()&lt;/script&gt;" in space_html
    assert "<script>safe_code()</script>" not in space_html

    # 7. Link de convite secreto desbloqueia espaço privado e regeneração revoga token antigo
    assert client_bruno.get(f"/celebrations/{priv_slug}?invite={priv_token}").status_code == 200

    res_regen = client_alice.post(f"/spaces/{priv_slug}/invite/regenerate")
    assert res_regen.status_code == 200
    new_token = res_regen.get_json()["invite_token"]
    assert new_token != priv_token

    assert client_bruno.get(f"/celebrations/{priv_slug}?invite={priv_token}").status_code == 403
    assert client_bruno.get(f"/celebrations/{priv_slug}?invite={new_token}").status_code == 200

    # 8. Remover imagem da galeria elimina o ficheiro físico local (self-hosted cleanup)
    res_del_img = client_alice.post(
        f"/spaces/{fol_slug}/welcome/delete-image",
        json={"image_url": gallery_urls[0]},
    )
    assert res_del_img.status_code == 200
    assert not gallery_disk_path.exists()


def test_e2e_dev_community_feed_isolation_mentions_and_bookmarks(
    app,
    create_user,
    create_follow,
):
    """Jornada completa da comunidade dev: posts públicos vs seguidores, menções, comentários e guardados."""
    alice = create_user(name="Alice Dev", email="a@example.com", username="alice_c")
    bruno = create_user(name="Bruno Follower", email="b@example.com", username="bruno_c")
    create_user(name="Carla Outsider", email="c@example.com", username="carla_c")

    # Bruno segue Alice; Carla NÃO segue Alice
    create_follow(bruno, alice, status="accepted")

    client_alice = app.test_client()
    client_bruno = app.test_client()
    client_carla = app.test_client()

    client_alice.post("/login", data={"email": "alice_c", "password": "SenhaSegura123!"})
    client_bruno.post("/login", data={"email": "bruno_c", "password": "SenhaSegura123!"})
    client_carla.post("/login", data={"email": "carla_c", "password": "SenhaSegura123!"})

    # Alice cria post público e post exclusivo para seguidores mencionando @bruno_c
    res_pub = client_alice.post(
        "/api/posts",
        json={
            "post_type": "kudos",
            "title": "Kudos à comunidade self-hosted",
            "body": "Excelente trabalho em migrar tudo para Docker!",
            "tags": "docker,selfhosted,python",
            "visibility": "public",
        },
    )
    assert res_pub.status_code == 201
    pub_id = res_pub.get_json()["post"]["id"]

    res_fol = client_alice.post(
        "/api/posts",
        json={
            "post_type": "snippet",
            "title": "Truque interno de performance PostgreSQL",
            "body": "Olha este índice parcial @bruno_c!",
            "code_snippet": "CREATE INDEX CONCURRENTLY idx_active ON wishes(space_id) WHERE deleted_at IS NULL;",
            "code_language": "sql",
            "tags": "postgresql,performance",
            "visibility": "followers",
        },
    )
    assert res_fol.status_code == 201
    fol_id = res_fol.get_json()["post"]["id"]

    # Carla (não seguidora) vê apenas o post público e recebe 403 no post de seguidores
    carla_explore = client_carla.get("/api/posts?scope=explore").get_json()["posts"]
    assert [p["id"] for p in carla_explore] == [pub_id]
    assert client_carla.get(f"/api/posts/{fol_id}").status_code == 403

    # Bruno (seguidor) vê ambos no feed "following", reage, guarda nos favoritos e comenta
    bruno_feed = client_bruno.get("/api/posts?scope=following").get_json()["posts"]
    assert {p["id"] for p in bruno_feed} == {pub_id, fol_id}

    assert client_bruno.post(f"/api/posts/{fol_id}/react", json={"reaction_type": "fire"}).status_code == 200
    bm_res = client_bruno.post(f"/api/posts/{fol_id}/bookmark")
    assert bm_res.status_code == 200
    assert bm_res.get_json()["is_bookmarked"] is True

    cmt_res = client_bruno.post(f"/api/posts/{fol_id}/comments", json={"content": "Guardado! Excelente dica."})
    assert cmt_res.status_code == 201

    # Página HTML /bookmarks exibe o snippet guardado
    bm_page = client_bruno.get("/bookmarks")
    assert bm_page.status_code == 200
    assert "Truque interno de performance PostgreSQL" in bm_page.get_data(as_text=True)

    # Bruno recebeu notificação de menção e Alice recebeu notificação de comentário/reação
    bruno_notifs = client_bruno.get("/api/notifications").get_json()["notifications"]
    assert any(n["notif_type"] == "mention" for n in bruno_notifs)
    alice_notifs = client_alice.get("/api/notifications").get_json()["notifications"]
    assert any(n["notif_type"] == "post_comment" for n in alice_notifs)


def test_e2e_cli_seed_admin_governance_and_csrf_enforcement(tmp_path):
    """Jornada operacional self-hosted: CLI `init-db`, CSRF real ativo, `/health` e governação Admin."""
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)

    os.environ["ADMIN_EMAIL"] = "root@elos.local"
    os.environ["ADMIN_USERNAME"] = "rootadmin"
    os.environ["ADMIN_PASSWORD"] = "RootAdmin123!"

    csrf_app = create_app(
        "config",
        test_config={
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "WTF_CSRF_ENABLED": True,
            "SECRET_KEY": "e2e-csrf-test-secret",
            "UPLOAD_FOLDER": str(upload_dir),
            "SESSION_COOKIE_SECURE": False,
        },
    )

    with csrf_app.app_context():
        runner = csrf_app.test_cli_runner()

        # CLI `init-db` é idempotente
        res1 = runner.invoke(args=["init-db"])
        assert res1.exit_code == 0
        res2 = runner.invoke(args=["init-db"])
        assert res2.exit_code == 0

        res_check = runner.invoke(args=["check-users"])
        assert res_check.exit_code == 0
        assert "rootadmin" in res_check.output

        client = csrf_app.test_client()

        # Healthcheck self-hosted
        health = client.get("/health")
        assert health.status_code == 200
        assert health.get_json()["status"] == "ok"

        # POST sem CSRF token deve ser bloqueado (400)
        no_csrf = client.post(
            "/login",
            data={"email": "root@elos.local", "password": "RootAdmin123!"},
        )
        assert no_csrf.status_code == 400

        # Extrair CSRF token real da página inicial e autenticar admin
        home_html = client.get("/").get_data(as_text=True)
        token = _extract_csrf_from_html(home_html)

        login_ok = client.post(
            "/login",
            data={"email": "root@elos.local", "password": "RootAdmin123!", "csrf_token": token},
        )
        assert login_ok.status_code == 200

        # Admin consulta métricas e alterna destaque do espaço usando header X-CSRFToken
        metrics = client.get("/admin/api/metrics")
        assert metrics.status_code == 200
        assert metrics.get_json()["metrics"]["total_users"] >= 1
        assert metrics.get_json()["metrics"]["total_spaces"] >= 1
        assert "global_terminal_enabled" not in metrics.get_json()["metrics"]

        featured = CelebrationSpace.query.filter_by(is_featured=True).first()
        assert featured is not None
        toggle_feat = client.post(
            f"/admin/spaces/{featured.id}/feature",
            headers={"X-CSRFToken": token},
        )
        assert toggle_feat.status_code == 200
        assert toggle_feat.get_json()["is_featured"] is False

        # Espaço renderiza com secções semânticas (sem terminal nem steps)
        space_html = client.get(f"/celebrations/{featured.slug}").get_data(as_text=True)
        assert 'id="celebration-workspace"' in space_html
        assert 'data-space-section="welcome"' in space_html
        assert "data-terminal-enabled" not in space_html
        assert "data-active-step" not in space_html

        db.session.remove()
        db.drop_all()
        db.engine.dispose()
