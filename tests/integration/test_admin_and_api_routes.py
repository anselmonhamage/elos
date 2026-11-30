"""Testes de integração de RBAC administrativo (/admin/*) e remoção de endpoints legados."""

from __future__ import annotations

from app.models import CelebrationSpace


class TestAdminRbacAndOperations:
    def test_admin_rbac_matrix_401_guest_403_member_writer_200_admin(
        self, client, create_user, create_space, login_as
    ):
        admin = create_user(name="Admin Root", email="admin@elos.test", username="admin_root", role_slug="admin")
        writer = create_user(name="Writer Dev", email="writer@elos.test", username="writer_dev", role_slug="writer")
        member = create_user(name="Member Dev", email="member@elos.test", username="member_dev", role_slug="user")
        space = create_space(owner=member, title="Espaço Público Moderação", visibility="public")

        endpoints = [
            ("GET", "/admin/api/metrics"),
            ("GET", "/admin/users"),
            ("POST", f"/admin/toggle-role/{member.id}"),
            ("POST", f"/admin/toggle-active/{member.id}"),
            ("POST", f"/admin/spaces/{space.id}/feature"),
        ]

        # 1. Guest -> 401 JSON em TODOS os endpoints /admin/*
        for method, path in endpoints:
            resp = client.open(path, method=method)
            assert resp.status_code == 401, f"Esperado 401 para guest em {method} {path}, obtido {resp.status_code}"
            assert resp.get_json()["success"] is False

        # 2. Membro normal -> 403 JSON em TODOS os endpoints /admin/*
        assert login_as(member.email).status_code == 200
        for method, path in endpoints:
            resp = client.open(path, method=method)
            assert resp.status_code == 403, f"Esperado 403 para member em {method} {path}, obtido {resp.status_code}"
            assert resp.get_json()["success"] is False
        client.get("/logout")

        # 3. Escritor (writer) -> 403 JSON em TODOS os endpoints /admin/*
        assert login_as(writer.email).status_code == 200
        for method, path in endpoints:
            resp = client.open(path, method=method)
            assert resp.status_code == 403, f"Esperado 403 para writer em {method} {path}, obtido {resp.status_code}"
            assert resp.get_json()["success"] is False
        client.get("/logout")

        # 4. Admin -> 200 JSON em TODOS os endpoints /admin/*
        assert login_as(admin.email).status_code == 200
        for method, path in endpoints:
            resp = client.open(path, method=method)
            assert resp.status_code == 200, f"Esperado 200 para admin em {method} {path}, obtido {resp.status_code}"
            assert resp.get_json()["success"] is True

    def test_admin_metrics_users_search_roles_suspend_and_feature(
        self, client, db, create_user, create_space, create_post, create_follow, login_as
    ):
        admin = create_user(name="Admin Principal", email="admin@elos.test", username="admin_main", role_slug="admin")
        other_admin = create_user(name="Admin Dois", email="admin2@elos.test", username="admin_two", role_slug="admin")
        member = create_user(name="Rafael Costa", email="rafael@elos.test", username="rafael_costa")

        pub_space = create_space(owner=member, title="Celebração Pública", visibility="public")
        priv_space = create_space(owner=member, title="Celebração Privada", visibility="private")
        create_post(author=member, title="Post de Métrica", visibility="public")
        create_follow(admin, member, status="accepted")

        assert login_as(admin.email).status_code == 200

        # 1. Métricas (sem campo legado global_terminal_enabled)
        m_resp = client.get("/admin/api/metrics")
        assert m_resp.status_code == 200
        m = m_resp.get_json()["metrics"]
        assert m["total_users"] == 3
        assert m["total_spaces"] == 2
        assert m["total_posts"] == 1
        assert m["total_follows"] == 1
        assert "global_terminal_enabled" not in m

        # 2. Listagem e pesquisa de utilizadores
        u_all = client.get("/admin/users").get_json()
        assert u_all["total"] == 3
        u_q = client.get("/admin/users?q=rafael").get_json()
        assert u_q["total"] == 1
        assert u_q["users"][0]["username"] == "rafael_costa"
        assert u_q["users"][0]["email"] == "rafael@elos.test"

        # 3. Alternar papel writer (conceder e revogar) + 404 inexistente
        r_grant = client.post(f"/admin/toggle-role/{member.id}")
        assert r_grant.status_code == 200
        assert r_grant.get_json()["is_writer"] is True

        r_revoke = client.post(f"/admin/toggle-role/{member.id}")
        assert r_revoke.status_code == 200
        assert r_revoke.get_json()["is_writer"] is False

        assert client.post("/admin/toggle-role/999999").status_code == 404

        # 4. Suspender e reativar conta; bloqueia auto-suspensão e suspender outro admin
        assert client.post(f"/admin/toggle-active/{admin.id}").status_code == 400
        assert client.post(f"/admin/toggle-active/{other_admin.id}").status_code == 400
        assert client.post("/admin/toggle-active/999999").status_code == 404

        susp = client.post(f"/admin/toggle-active/{member.id}")
        assert susp.status_code == 200
        assert susp.get_json()["is_active_account"] is False

        # Verifica que membro suspenso é barrado no login
        client.get("/logout")
        assert login_as(member.email).status_code == 403

        # Reativa membro
        assert login_as(admin.email).status_code == 200
        react = client.post(f"/admin/toggle-active/{member.id}")
        assert react.status_code == 200
        assert react.get_json()["is_active_account"] is True

        # 5. Destaque de espaço: permitido em público, rejeitado em privado, 404 inexistente
        f_on = client.post(f"/admin/spaces/{pub_space.id}/feature")
        assert f_on.status_code == 200
        assert f_on.get_json()["is_featured"] is True
        assert db.session.get(CelebrationSpace, pub_space.id).is_featured is True

        f_off = client.post(f"/admin/spaces/{pub_space.id}/feature")
        assert f_off.status_code == 200
        assert f_off.get_json()["is_featured"] is False

        assert client.post(f"/admin/spaces/{priv_space.id}/feature").status_code == 400
        assert client.post("/admin/spaces/999999/feature").status_code == 404


class TestLegacyTerminalAndStepsRemoved:
    def test_legacy_endpoints_return_404_and_space_sections_work(
        self, client, create_user, create_space, login_as
    ):
        owner = create_user(name="Admin Clean", email="clean@elos.test", username="clean_admin", role_slug="admin")
        space = create_space(owner=owner, title="Espaço Sem Legado", visibility="public")
        assert login_as(owner.email).status_code == 200

        # Endpoints legados de terminal e steps não existem mais
        assert client.post("/api/steps/active", json={"step": 2}).status_code == 404
        assert client.post("/api/terminal", json={"command": "help"}).status_code == 404
        assert client.post(f"/api/spaces/{space.slug}/terminal", json={"command": "help"}).status_code == 404
        assert client.get(f"/api/spaces/{space.slug}/terminal/commands").status_code == 404
        assert client.post("/admin/toggle-terminal").status_code == 404

        # Espaço navega por secções semânticas (?section=welcome|message|mural)
        for sec in ("welcome", "message", "mural"):
            html = client.get(f"/celebrations/{space.slug}?section={sec}").get_data(as_text=True)
            assert f'data-active-section="{sec}"' in html
            assert f'data-space-section="{sec}"' in html
