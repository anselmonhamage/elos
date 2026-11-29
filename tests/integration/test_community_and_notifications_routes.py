"""Testes de integração do Hub HTML, Comunidade Dev (posts/reações/bookmarks/comentários), Notificações e Pesquisa Global."""

from __future__ import annotations

from datetime import date

from app.models import Notification


class TestHtmlPagesRendering:
    def test_hub_explore_spaces_and_bookmarks_render_cleanly(
        self, client, create_user, create_space, create_post, create_follow, login_as
    ):
        today = date.today()
        alice = create_user(
            name="Alice Hub",
            email="alice@elos.test",
            username="alice_hub",
            birthday_day=today.day,
            birthday_month=today.month,
        )
        bob = create_user(name="Bob Hub", email="bob@elos.test", username="bob_hub")
        create_follow(bob, alice, status="accepted")

        space = create_space(owner=alice, title="Celebração Destaque", visibility="public", is_featured=True)
        post = create_post(
            author=alice,
            title="Guia Self-Hosted Flask",
            body="Rodando tudo com Docker Compose e SQLite/Postgres.",
            post_type="snippet",
            tags="python,docker",
            code_snippet="print('hello elos')",
            code_language="python",
        )

        # Guest: /, /explore, /spaces renderizam 200 sem erros de template; /bookmarks redireciona (302)
        r_home_guest = client.get("/")
        assert r_home_guest.status_code == 200
        assert "Guia Self-Hosted Flask" in r_home_guest.get_data(as_text=True)
        assert space.title in r_home_guest.get_data(as_text=True)

        assert client.get("/explore?type=snippet&tag=python&q=Flask").status_code == 200
        assert client.get("/community").status_code == 200

        r_spaces = client.get("/spaces?scope=explore&occasion=birthday")
        assert r_spaces.status_code == 200
        assert space.title in r_spaces.get_data(as_text=True)

        assert client.get("/bookmarks").status_code == 302

        # Autenticado: / usa tab following + renderiza aniversariantes com birthday_label
        assert login_as("bob@elos.test").status_code == 200
        r_home_auth = client.get("/")
        assert r_home_auth.status_code == 200
        html_auth = r_home_auth.get_data(as_text=True)
        assert "Guia Self-Hosted Flask" in html_auth
        assert "Alice Hub" in html_auth
        assert "Hoje!" in html_auth

        assert client.get("/?tab=explore").status_code == 200
        assert client.get("/spaces?scope=following").status_code == 200
        assert client.get("/spaces?scope=mine").status_code == 200

        # Guarda post e verifica /bookmarks
        assert client.post(f"/api/posts/{post.id}/bookmark").status_code == 200
        r_bm = client.get("/bookmarks")
        assert r_bm.status_code == 200
        assert "Guia Self-Hosted Flask" in r_bm.get_data(as_text=True)


class TestCommunityPostsApiAndPrivacy:
    def test_create_list_feed_isolation_react_bookmark_comments_and_delete(
        self, client, create_user, create_follow, login_as
    ):
        alice = create_user(name="Alice Dev", email="alice@elos.test", username="alice_dev")
        follower = create_user(name="Seguidor Dev", email="fol@elos.test", username="fol_dev")
        create_user(name="Estranho Dev", email="str@elos.test", username="str_dev")
        pending = create_user(name="Pendente Dev", email="pend@elos.test", username="pend_dev")

        create_follow(follower, alice, status="accepted")
        create_follow(pending, alice, status="pending")

        # Guest não pode criar post -> 401
        assert client.post("/api/posts", json={"title": "Sem login", "body": "Corpo"}).status_code == 401

        # Alice cria post público e post followers-only (com XSS testado e @menção)
        assert login_as("alice@elos.test").status_code == 200
        pub_resp = client.post(
            "/api/posts",
            data={
                "post_type": "snippet",
                "title": "Dica Python <script>alert(1)</script>",
                "body": "Olá @fol_dev, confira este snippet seguro!",
                "code_snippet": "const x = '<script>safe_in_code</script>';",
                "code_language": "js",
                "tags": "python, security",
                "visibility": "public",
            },
        )
        assert pub_resp.status_code == 201
        pub_post = pub_resp.get_json()["post"]
        assert "<script>" not in pub_post["title"]
        assert "python" in pub_post["tags"]

        fol_resp = client.post(
            "/api/posts",
            json={
                "post_type": "kudos",
                "title": "Segredo dos Seguidores",
                "body": "Conteúdo exclusivo para minha rede aprovada.",
                "visibility": "followers",
            },
        )
        assert fol_resp.status_code == 201
        fol_post = fol_resp.get_json()["post"]
        client.get("/logout")

        # Guest no /api/posts (explore): vê apenas o público
        guest_feed = client.get("/api/posts?scope=explore")
        assert guest_feed.status_code == 200
        guest_ids = [p["id"] for p in guest_feed.get_json()["posts"]]
        assert pub_post["id"] in guest_ids
        assert fol_post["id"] not in guest_ids
        assert client.get(f"/api/posts/{fol_post['id']}").status_code == 403

        # Pendente NÃO vê followers-only no feed nem no detalhe nem pode reagir/comentar/guardar
        assert login_as("pend@elos.test").status_code == 200
        pend_feed = client.get("/api/posts?scope=following")
        assert fol_post["id"] not in [p["id"] for p in pend_feed.get_json()["posts"]]
        assert client.get(f"/api/posts/{fol_post['id']}").status_code == 403
        assert client.post(f"/api/posts/{fol_post['id']}/react", json={"reaction_type": "heart"}).status_code == 403
        assert client.post(f"/api/posts/{fol_post['id']}/bookmark").status_code == 403
        assert client.post(f"/api/posts/{fol_post['id']}/comments", json={"content": "Oi"}).status_code == 403
        client.get("/logout")

        # Seguidor ACEITE vê ambos no scope=following, reage, guarda e comenta!
        assert login_as("fol@elos.test").status_code == 200
        fol_feed = client.get("/api/posts?scope=following")
        fol_ids = [p["id"] for p in fol_feed.get_json()["posts"]]
        assert pub_post["id"] in fol_ids
        assert fol_post["id"] in fol_ids

        # Mas explore NUNCA exibe followers-only!
        exp_ids = [p["id"] for p in client.get("/api/posts?scope=explore").get_json()["posts"]]
        assert fol_post["id"] not in exp_ids

        # Reação: adicionar rocket -> trocar para fire -> remover fire; reação inválida -> 400
        assert client.post(f"/api/posts/{fol_post['id']}/react", json={"reaction_type": "invalid"}).status_code == 400
        r1 = client.post(f"/api/posts/{fol_post['id']}/react", json={"reaction_type": "rocket"})
        assert r1.status_code == 200
        assert r1.get_json()["my_reaction"] == "rocket"
        assert r1.get_json()["likes_count"] == 1

        r2 = client.post(f"/api/posts/{fol_post['id']}/react", json={"reaction_type": "fire"})
        assert r2.status_code == 200
        assert r2.get_json()["my_reaction"] == "fire"

        r3 = client.post(f"/api/posts/{fol_post['id']}/react", json={"reaction_type": "fire"})
        assert r3.status_code == 200
        assert r3.get_json()["my_reaction"] is None
        assert r3.get_json()["likes_count"] == 0

        # Bookmark toggle ON / OFF
        bm1 = client.post(f"/api/posts/{fol_post['id']}/bookmark")
        assert bm1.status_code == 200
        assert bm1.get_json()["bookmarked"] is True
        assert bm1.get_json()["is_bookmarked"] is True

        bm_list = client.get("/api/posts?scope=bookmarks").get_json()["posts"]
        assert any(p["id"] == fol_post["id"] for p in bm_list)

        bm2 = client.post(f"/api/posts/{fol_post['id']}/bookmark")
        assert bm2.get_json()["bookmarked"] is False

        # Comentários: adicionar com @menção, listar e apagar
        c_resp = client.post(
            f"/api/posts/{pub_post['id']}/comments",
            json={"content": "Excelente dica @str_dev!"},
        )
        assert c_resp.status_code == 201
        comment_id = c_resp.get_json()["comment"]["id"]
        assert c_resp.get_json()["comments_count"] == 1

        c_list = client.get(f"/api/posts/{pub_post['id']}/comments")
        assert c_list.status_code == 200
        assert len(c_list.get_json()["comments"]) == 1

        # Estranho não pode apagar comentário nem post -> 403
        client.get("/logout")
        assert login_as("str@elos.test").status_code == 200
        assert client.delete(f"/api/posts/comments/{comment_id}").status_code == 403
        assert client.delete(f"/api/posts/{pub_post['id']}").status_code == 403

        # Estranho recebeu notificação de @menção no comentário!
        notifs_str = client.get("/api/notifications").get_json()
        assert notifs_str["unread_count"] >= 1
        assert any(n["notif_type"] == "mention" for n in notifs_str["notifications"])
        client.get("/logout")

        # Autor do post pode apagar comentário alheio e apagar o próprio post
        assert login_as("alice@elos.test").status_code == 200
        assert client.delete(f"/api/posts/{pub_post['id']}/comments/{comment_id}").status_code == 200
        assert client.delete(f"/api/posts/{pub_post['id']}").status_code == 200
        assert client.get(f"/api/posts/{pub_post['id']}").status_code == 404


class TestNotificationsAndGlobalSearch:
    def test_notifications_with_pending_requests_and_mark_read(self, client, create_user, login_as):
        target = create_user(
            name="Alvo Privado",
            email="target@elos.test",
            username="target_priv",
            is_private_account=True,
        )
        create_user(name="Ator Dev", email="actor@elos.test", username="actor_dev")

        # Guest -> 401
        assert client.get("/api/notifications").status_code == 401
        assert client.post("/api/notifications/read", json={}).status_code == 401

        # Ator pede para seguir (cria pending request + notificação) e menciona em post
        assert login_as("actor@elos.test").status_code == 200
        assert client.post(f"/api/social/follow/{target.id}").status_code == 200
        assert (
            client.post(
                "/api/posts",
                json={
                    "title": "Shoutout especial",
                    "body": "Parabéns @target_priv pelo projeto incrível!",
                    "visibility": "public",
                },
            ).status_code
            == 201
        )
        client.get("/logout")

        # Alvo consulta /api/notifications -> recebe notificações + pending_requests
        assert login_as("target@elos.test").status_code == 200
        n_resp = client.get("/api/notifications")
        assert n_resp.status_code == 200
        ndata = n_resp.get_json()
        assert ndata["unread_count"] >= 2
        assert len(ndata["pending_requests"]) == 1
        assert ndata["pending_requests"][0]["follower_username"] == "actor_dev"

        # Marca 1 notificação como lida
        first_id = ndata["notifications"][0]["id"]
        mark_one = client.post("/api/notifications/read", json={"notification_id": first_id})
        assert mark_one.status_code == 200
        assert mark_one.get_json()["marked_count"] == 1
        assert mark_one.get_json()["unread_count"] == ndata["unread_count"] - 1

        # Marca todas como lidas
        mark_all = client.post("/api/notifications/read", json={})
        assert mark_all.status_code == 200
        assert mark_all.get_json()["unread_count"] == 0
        assert Notification.query.filter_by(recipient_id=target.id, is_read=False).count() == 0

    def test_global_search_respects_privacy_and_never_leaks_secrets(
        self, client, create_user, create_space, create_post, create_follow, login_as
    ):
        owner = create_user(name="Elisa Quantum", email="elisa_secret@elos.test", username="elisa_q")
        follower = create_user(name="Seguidor Q", email="folq@elos.test", username="fol_q")
        create_user(name="Estranho Q", email="strq@elos.test", username="str_q")

        create_follow(follower, owner, status="accepted")

        pub_space = create_space(owner=owner, title="Quantum Public Space", visibility="public")
        fol_space = create_space(owner=owner, title="Quantum Followers Space", visibility="followers")
        priv_space = create_space(owner=owner, title="Quantum Private Space", visibility="private")

        pub_post = create_post(author=owner, title="Quantum Public Post", visibility="public")
        fol_post = create_post(author=owner, title="Quantum Followers Post", visibility="followers")

        # 1. Guest busca "Quantum": só públicos, zero e-mails, zero invite_tokens!
        r_guest = client.get("/api/search?q=Quantum").get_json()
        assert len(r_guest["users"]) == 1
        assert "email" not in r_guest["users"][0]
        assert [s["id"] for s in r_guest["spaces"]] == [pub_space.id]
        assert "invite_token" not in r_guest["spaces"][0]
        assert [p["id"] for p in r_guest["posts"]] == [pub_post.id]

        # 2. Estranho autenticado: continua vendo apenas públicos!
        assert login_as("strq@elos.test").status_code == 200
        r_str = client.get("/api/search?q=Quantum").get_json()
        assert [s["id"] for s in r_str["spaces"]] == [pub_space.id]
        assert [p["id"] for p in r_str["posts"]] == [pub_post.id]
        client.get("/logout")

        # 3. Seguidor aceite: vê público + followers, mas NUNCA o espaço privado!
        assert login_as("folq@elos.test").status_code == 200
        r_fol = client.get("/api/search?q=Quantum").get_json()
        fol_space_ids = {s["id"] for s in r_fol["spaces"]}
        fol_post_ids = {p["id"] for p in r_fol["posts"]}
        assert pub_space.id in fol_space_ids
        assert fol_space.id in fol_space_ids
        assert priv_space.id not in fol_space_ids
        assert pub_post.id in fol_post_ids
        assert fol_post.id in fol_post_ids
        for sp in r_fol["spaces"]:
            assert "invite_token" not in sp
