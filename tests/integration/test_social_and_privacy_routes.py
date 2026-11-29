"""Testes de integração de perfil público, grafo social e isolamento de privacidade."""

from __future__ import annotations

from app.models import Follow


class TestProfileAndSocialGraphRoutes:
    def test_public_profile_aliases_and_no_email_leak(self, client, create_user, create_space, create_post):
        alice = create_user(name="Alice Dev", email="alice_secret@elos.test", username="alice_dev")
        create_space(owner=alice, title="Aniversário Público da Alice", visibility="public")
        create_post(author=alice, title="Post Público da Alice", visibility="public")

        for path in ("/@alice_dev", "/u/alice_dev"):
            resp = client.get(path)
            assert resp.status_code == 200
            html = resp.get_data(as_text=True)
            assert "Alice Dev" in html
            assert "@alice_dev" in html
            assert "Aniversário Público da Alice" in html
            assert "Post Público da Alice" in html
            assert "alice_secret@elos.test" not in html

        assert client.get("/@utilizador_inexistente").status_code == 404

    def test_follow_public_dev_by_id_and_username_and_unfollow(self, client, create_user, login_as):
        alice = create_user(name="Alice Public", email="alice@elos.test", username="alice_pub")
        bob = create_user(name="Bob Dev", email="bob@elos.test", username="bob_dev")

        # Guest -> 401
        assert client.post(f"/api/social/follow/{alice.id}").status_code == 401

        assert login_as("bob@elos.test").status_code == 200

        # Auto-seguimento bloqueado -> 400
        assert client.post(f"/api/social/follow/{bob.id}").status_code == 400

        # Seguir por ID -> aceite imediatamente
        follow_resp = client.post(f"/api/social/follow/{alice.id}")
        assert follow_resp.status_code == 200
        fdata = follow_resp.get_json()
        assert fdata["success"] is True
        assert fdata["status"] == "accepted"
        assert fdata["relationship_status"] == "following"
        assert fdata["counts"]["followers"] == 1
        assert fdata["followers_count"] == 1

        # Listas públicas de seguidores / seguindo sem vazar e-mails
        followers_resp = client.get("/api/social/users/alice_pub/followers")
        assert followers_resp.status_code == 200
        fl_data = followers_resp.get_json()
        assert fl_data["total"] == 1
        assert fl_data["users"][0]["username"] == "bob_dev"
        assert "email" not in fl_data["users"][0]

        following_resp = client.get("/api/social/users/bob_dev/following")
        assert following_resp.status_code == 200
        assert following_resp.get_json()["users"][0]["username"] == "alice_pub"

        # Deixar de seguir por ID
        unfollow_resp = client.post(f"/api/social/unfollow/{alice.id}")
        assert unfollow_resp.status_code == 200
        assert unfollow_resp.get_json()["relationship_status"] == "none"
        assert unfollow_resp.get_json()["counts"]["followers"] == 0

        # Seguir por @username (como faz social.js) e remover com DELETE
        follow_by_name = client.post("/api/social/follow/alice_pub")
        assert follow_by_name.status_code == 200
        assert follow_by_name.get_json()["status"] == "accepted"

        del_follow = client.delete("/api/social/follow/alice_pub")
        assert del_follow.status_code == 200
        assert del_follow.get_json()["relationship_status"] == "none"

    def test_private_account_pending_request_accept_and_privacy_isolation(
        self, client, create_user, create_space, create_post, login_as
    ):
        owner = create_user(
            name="Sofia Privada",
            email="sofia@elos.test",
            username="sofia_priv",
            is_private_account=True,
        )
        viewer = create_user(name="Lucas Dev", email="lucas@elos.test", username="lucas_dev")
        create_user(name="Marcos Dev", email="marcos@elos.test", username="marcos_dev")

        pub_space = create_space(owner=owner, title="Espaço Público Sofia", visibility="public")
        fol_space = create_space(owner=owner, title="Espaço Seguidores Sofia", visibility="followers")
        priv_space = create_space(owner=owner, title="Espaço Secreto Sofia", visibility="private")

        create_post(author=owner, title="Post Público Sofia", visibility="public")
        fol_post = create_post(author=owner, title="Post Exclusivo Seguidores Sofia", visibility="followers")

        # 1. Lucas (não seguidor) pede para seguir Sofia (conta privada) -> pending
        assert login_as("lucas@elos.test").status_code == 200
        req_resp = client.post(f"/api/social/follow/{owner.id}")
        assert req_resp.status_code == 200
        assert req_resp.get_json()["status"] == "pending"
        assert req_resp.get_json()["relationship_status"] == "pending"

        # Enquanto pending: Lucas NÃO vê followers-only no perfil, lista de seguidores, espaço ou post
        profile_pending = client.get("/@sofia_priv")
        assert profile_pending.status_code == 200
        html_pending = profile_pending.get_data(as_text=True)
        assert pub_space.title in html_pending
        assert fol_space.title not in html_pending
        assert priv_space.title not in html_pending
        assert "Post Público Sofia" in html_pending
        assert fol_post.title not in html_pending

        assert client.get("/api/social/users/sofia_priv/followers").status_code == 403
        assert client.get(f"/celebrations/{fol_space.slug}").status_code == 403
        assert client.get(f"/api/posts/{fol_post.id}").status_code == 403

        # 2. Marcos (estranho) tenta aceitar pedido destinado a Sofia -> 404
        follow_link = Follow.query.filter_by(follower_id=viewer.id, followed_id=owner.id).first()
        assert follow_link is not None

        client.get("/logout")
        assert login_as("marcos@elos.test").status_code == 200
        assert client.post(f"/api/social/requests/{follow_link.id}/accept").status_code == 404

        # 3. Sofia lista pedidos pendentes e aceita Lucas
        client.get("/logout")
        assert login_as("sofia@elos.test").status_code == 200

        reqs_list = client.get("/api/social/requests")
        assert reqs_list.status_code == 200
        req_items = reqs_list.get_json()["requests"]
        assert len(req_items) == 1
        assert req_items[0]["follower_username"] == "lucas_dev"

        accept_resp = client.post(f"/api/social/requests/{follow_link.id}/accept")
        assert accept_resp.status_code == 200
        assert accept_resp.get_json()["success"] is True

        # 4. Agora Lucas (seguidor aceite) vê followers-only, mas NUNCA o espaço privado!
        client.get("/logout")
        assert login_as("lucas@elos.test").status_code == 200

        profile_accepted = client.get("/@sofia_priv")
        assert profile_accepted.status_code == 200
        html_accepted = profile_accepted.get_data(as_text=True)
        assert fol_space.title in html_accepted
        assert fol_post.title in html_accepted
        assert priv_space.title not in html_accepted

        assert client.get("/api/social/users/sofia_priv/followers").status_code == 200
        assert client.get(f"/celebrations/{fol_space.slug}").status_code == 200
        assert client.get(f"/api/posts/{fol_post.id}").status_code == 200
        assert client.get(f"/celebrations/{priv_space.slug}").status_code == 403

        # 5. Após unfollow, acesso é revogado imediatamente
        assert client.post(f"/api/social/unfollow/{owner.id}").status_code == 200
        assert client.get(f"/celebrations/{fol_space.slug}").status_code == 403
        assert client.get(f"/api/posts/{fol_post.id}").status_code == 403

    def test_private_account_reject_request_keeps_content_locked(
        self, client, create_user, create_post, login_as
    ):
        owner = create_user(
            name="Helena Privada",
            email="helena@elos.test",
            username="helena_priv",
            is_private_account=True,
        )
        requester = create_user(name="Pedro Dev", email="pedro@elos.test", username="pedro_dev")
        secret_post = create_post(author=owner, title="Nota Secreta Seguidores", visibility="followers")

        assert login_as("pedro@elos.test").status_code == 200
        assert client.post(f"/api/social/follow/{owner.id}").get_json()["status"] == "pending"
        link = Follow.query.filter_by(follower_id=requester.id, followed_id=owner.id).first()

        client.get("/logout")
        assert login_as("helena@elos.test").status_code == 200
        rej = client.post(f"/api/social/requests/{link.id}/reject")
        assert rej.status_code == 200

        client.get("/logout")
        assert login_as("pedro@elos.test").status_code == 200
        assert client.get(f"/api/posts/{secret_post.id}").status_code == 403

    def test_discover_devs_search_and_suggestions(self, client, create_user):
        create_user(
            name="Tiago Rust",
            email="tiago@elos.test",
            username="tiago_rust",
            tech_stack="Rust,WebAssembly,Linux",
        )
        create_user(
            name="Marina Python",
            email="marina@elos.test",
            username="marina_py",
            tech_stack="Python,Flask,PostgreSQL",
        )

        # Pesquisa por stack/termo
        search_resp = client.get("/api/social/discover?q=Rust")
        assert search_resp.status_code == 200
        sdata = search_resp.get_json()
        assert sdata["total"] == 1
        assert sdata["users"][0]["username"] == "tiago_rust"
        assert "email" not in sdata["users"][0]

        # Sem termo -> sugestões
        sug_resp = client.get("/api/social/discover")
        assert sug_resp.status_code == 200
        assert sug_resp.get_json()["total"] >= 2
