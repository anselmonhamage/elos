"""Testes de integração de Espaços de Celebração, matriz de acesso, galeria, mural e terminal."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from app.models import CelebrationSpace, TerminalCommand


class TestSpaceCreationAndAccessMatrix:
    def test_create_space_form_and_json_and_auth_boundary(self, client, create_user, login_as):
        # Guest -> 401
        assert client.post("/spaces/create", json={"title": "Sem Login"}).status_code == 401

        create_user(name="Ana Host", email="ana@elos.test", username="ana_host")
        assert login_as("ana@elos.test").status_code == 200

        # Título curto -> 400
        assert client.post("/spaces/create", json={"title": "Oi"}).status_code == 400

        # Criação via FormData (público)
        resp_pub = client.post(
            "/spaces/create",
            data={
                "title": "Aniversário Dev da Ana",
                "subtitle": "Celebrando 10 anos de código!",
                "occasion_type": "birthday",
                "visibility": "public",
                "who_can_wish": "authenticated",
                "terminal_enabled": "y",
            },
        )
        assert resp_pub.status_code == 201
        pdata = resp_pub.get_json()
        assert pdata["success"] is True
        assert pdata["redirect_url"] == f"/celebrations/{pdata['space']['slug']}"
        assert pdata["space"]["invite_token"]  # dono recebe o token

        # Criação via JSON (privado)
        resp_priv = client.post(
            "/spaces/create",
            json={
                "title": "Deploy Privado v3.0",
                "occasion_type": "launch",
                "visibility": "private",
                "who_can_wish": "authenticated",
            },
        )
        assert resp_priv.status_code == 201
        assert resp_priv.get_json()["space"]["visibility"] == "private"

    def test_visibility_access_matrix_and_invite_token_isolation(
        self, client, create_user, create_space, create_follow, login_as
    ):
        owner = create_user(name="Dono", email="owner@elos.test", username="owner_dev")
        admin = create_user(name="Admin", email="admin@elos.test", username="admin_dev", role_slug="admin")
        accepted_follower = create_user(name="Seguidor", email="follower@elos.test", username="follower_dev")
        pending_follower = create_user(name="Pendente", email="pending@elos.test", username="pending_dev")
        create_user(name="Estranho", email="stranger@elos.test", username="stranger_dev")

        create_follow(accepted_follower, owner, status="accepted")
        create_follow(pending_follower, owner, status="pending")

        pub_space = create_space(owner=owner, title="Espaço Público", visibility="public")
        fol_space = create_space(owner=owner, title="Espaço Seguidores", visibility="followers")
        priv_space = create_space(owner=owner, title="Espaço Privado", visibility="private")

        assert client.get("/celebrations/nao-existe").status_code == 404

        # 1. Guest: vê público (aliases /celebrations, /c, /s), bloqueado (403) em followers e private
        for alias in (f"/celebrations/{pub_space.slug}", f"/c/{pub_space.slug}", f"/s/{pub_space.slug}"):
            r = client.get(alias)
            assert r.status_code == 200
            # Nunca vaza invite_token para não-donos!
            assert pub_space.invite_token not in r.get_data(as_text=True)

        locked_fol = client.get(f"/celebrations/{fol_space.slug}")
        assert locked_fol.status_code == 403
        assert fol_space.invite_token not in locked_fol.get_data(as_text=True)

        locked_priv = client.get(f"/celebrations/{priv_space.slug}")
        assert locked_priv.status_code == 403
        assert priv_space.invite_token not in locked_priv.get_data(as_text=True)

        # Guest com invite token válido consegue ver espaço privado; token inválido -> 403
        assert client.get(f"/celebrations/{priv_space.slug}?invite=token-invalido").status_code == 403
        assert client.get(f"/celebrations/{priv_space.slug}?invite={priv_space.invite_token}").status_code == 200

        # 2. Estranho autenticado: bloqueado em followers e private
        assert login_as("stranger@elos.test").status_code == 200
        assert client.get(f"/celebrations/{fol_space.slug}").status_code == 403
        assert client.get(f"/celebrations/{priv_space.slug}").status_code == 403
        client.get("/logout")

        # 3. Seguidor PENDENTE: ainda bloqueado em followers e private!
        assert login_as("pending@elos.test").status_code == 200
        assert client.get(f"/celebrations/{fol_space.slug}").status_code == 403
        assert client.get(f"/celebrations/{priv_space.slug}").status_code == 403
        client.get("/logout")

        # 4. Seguidor ACEITE: vê followers (sem ver invite_token!), bloqueado em private sem convite
        assert login_as("follower@elos.test").status_code == 200
        ok_fol = client.get(f"/celebrations/{fol_space.slug}")
        assert ok_fol.status_code == 200
        assert fol_space.invite_token not in ok_fol.get_data(as_text=True)
        assert client.get(f"/celebrations/{priv_space.slug}").status_code == 403
        client.get("/logout")

        # 5. Dono: vê todos e recebe o invite_token no modal de configurações
        assert login_as("owner@elos.test").status_code == 200
        owner_priv = client.get(f"/celebrations/{priv_space.slug}")
        assert owner_priv.status_code == 200
        assert priv_space.invite_token in owner_priv.get_data(as_text=True)
        client.get("/logout")

        # 6. Admin: vê todos os espaços
        assert login_as(admin.email).status_code == 200
        assert client.get(f"/celebrations/{fol_space.slug}").status_code == 200
        assert client.get(f"/celebrations/{priv_space.slug}").status_code == 200


class TestSpaceEditingGalleryAndInviteRoutes:
    def test_edit_welcome_upload_delete_image_special_settings_invite_and_delete(
        self, app, client, db, create_user, create_space, login_as, sample_image_bytes
    ):
        owner = create_user(name="Lívia", email="livia@elos.test", username="livia_dev")
        create_user(name="Outro", email="other@elos.test", username="other_dev")
        space = create_space(owner=owner, title="Festa da Lívia", visibility="private")
        old_token = space.invite_token

        # Não-dono recebe 403 em todas as rotas de edição/gestão
        assert login_as("other@elos.test").status_code == 200
        assert client.post(f"/spaces/{space.slug}/settings", json={"title": "Hack"}).status_code == 403
        assert client.post(f"/spaces/{space.slug}/welcome", json={"title": "X", "content": "Y"}).status_code == 403
        assert client.post(f"/spaces/{space.slug}/welcome/delete-image", json={"filename": "a.png"}).status_code == 403
        assert client.post(f"/spaces/{space.slug}/special-message", json={"title": "X", "content": "Y"}).status_code == 403
        assert client.post(f"/spaces/{space.slug}/invite/regenerate").status_code == 403
        assert client.post(f"/spaces/{space.slug}/delete").status_code == 403
        client.get("/logout")

        # Dono edita welcome + faz upload de PNG local
        assert login_as("livia@elos.test").status_code == 200
        up_resp = client.post(
            f"/spaces/{space.slug}/welcome",
            data={
                "title": "Bem-vindos à Festa!",
                "content": "Fotos incríveis da equipa.",
                "image_fit": "cover",
                "append_images": "y",
                "images": (sample_image_bytes("PNG"), "party.png"),
            },
            content_type="multipart/form-data",
        )
        assert up_resp.status_code == 200
        up_data = up_resp.get_json()
        assert up_data["success"] is True
        assert up_data["image_fit"] == "cover"
        assert len(up_data["images"]) == 1
        img_url = up_data["images"][0]
        img_disk = Path(app.config["UPLOAD_FOLDER"]) / img_url.replace("/static/uploads/", "")
        assert img_disk.is_file()

        # Upload de imagem corrompida falha com 400
        bad_up = client.post(
            f"/spaces/{space.slug}/welcome",
            data={
                "title": "Bem-vindos",
                "content": "Conteúdo",
                "images": (BytesIO(b"corrupted-not-image"), "bad.png"),
            },
            content_type="multipart/form-data",
        )
        assert bad_up.status_code == 400

        # Remoção da imagem apaga do DB e do disco
        del_img = client.post(
            f"/spaces/{space.slug}/welcome/delete-image",
            json={"filename": img_url},
        )
        assert del_img.status_code == 200
        assert del_img.get_json()["images"] == []
        assert not img_disk.exists()

        # Atualiza mensagem especial com sanitização de XSS
        spec_resp = client.post(
            f"/spaces/{space.slug}/special-message",
            data={
                "title": "Carta Especial <script>alert(1)</script>",
                "content": "Primeiro parágrafo.\n\nSegundo parágrafo com carinho!",
            },
        )
        assert spec_resp.status_code == 200
        spec_data = spec_resp.get_json()
        assert "<script>" not in spec_data["title"]
        assert "Segundo parágrafo" in spec_data["content"]

        # Atualiza settings do espaço
        set_resp = client.post(
            f"/spaces/{space.slug}/settings",
            json={"title": "Festa Atualizada da Lívia", "who_can_wish": "followers"},
        )
        assert set_resp.status_code == 200
        assert set_resp.get_json()["space"]["title"] == "Festa Atualizada da Lívia"
        assert set_resp.get_json()["space"]["who_can_wish"] == "followers"

        # Regenera invite token -> token antigo deixa de funcionar imediatamente
        regen = client.post(f"/spaces/{space.slug}/invite/regenerate")
        assert regen.status_code == 200
        new_token = regen.get_json()["invite_token"]
        assert new_token != old_token
        assert regen.get_json()["invite_url"].endswith(f"?invite={new_token}")

        client.get("/logout")
        assert client.get(f"/celebrations/{space.slug}?invite={old_token}").status_code == 403
        assert client.get(f"/celebrations/{space.slug}?invite={new_token}").status_code == 200

        # Dono elimina espaço -> 404 após exclusão
        assert login_as("livia@elos.test").status_code == 200
        del_space = client.delete(f"/spaces/{space.slug}")
        assert del_space.status_code == 200
        assert db.session.get(CelebrationSpace, space.id) is None
        assert client.get(f"/celebrations/{space.slug}").status_code == 404


class TestWishesAndTerminalRoutes:
    def test_wishes_who_can_wish_enforcement_xss_react_pin_reply_delete(
        self, client, create_user, create_space, create_follow, login_as
    ):
        owner = create_user(name="Anfitrião", email="host@elos.test", username="host_dev")
        create_user(name="Membro", email="member@elos.test", username="member_dev")
        follower = create_user(name="Seguidor", email="fol@elos.test", username="fol_dev")
        create_user(name="Escritor", email="writer@elos.test", username="writer_dev", role_slug="writer")

        create_follow(follower, owner, status="accepted")

        space_fol = create_space(owner=owner, title="Mural Seguidores", visibility="public", who_can_wish="followers")
        space_writers = create_space(owner=owner, title="Mural Writers", visibility="public", who_can_wish="writers_only")
        space_priv = create_space(owner=owner, title="Mural Privado", visibility="private", who_can_wish="authenticated")

        # Guest -> 401
        assert client.post(f"/spaces/{space_fol.slug}/wishes", json={"message": "Parabéns!"}).status_code == 401

        # Membro (não seguidor, não writer) bloqueado (403) em followers e writers_only e private sem convite
        assert login_as("member@elos.test").status_code == 200
        assert client.post(f"/spaces/{space_fol.slug}/wishes", json={"message": "Oi!"}).status_code == 403
        assert client.post(f"/spaces/{space_writers.slug}/wishes", json={"message": "Oi!"}).status_code == 403
        assert client.post(f"/spaces/{space_priv.slug}/wishes", json={"message": "Oi!"}).status_code == 403

        # Membro COM invite_token válido consegue enviar felicitação no espaço privado!
        w_priv = client.post(
            f"/spaces/{space_priv.slug}/wishes",
            json={
                "message": "Parabéns! <script>alert('xss')</script>",
                "code_snippet": "console.log('<img src=x onerror=alert(1)>');",
                "invite_token": space_priv.invite_token,
            },
        )
        assert w_priv.status_code == 201
        priv_wish = w_priv.get_json()["wish"]
        assert "<script>" not in priv_wish["message"]
        # Verifica escape seguro no HTML renderizado
        priv_html = client.get(f"/celebrations/{space_priv.slug}?invite={space_priv.invite_token}").get_data(as_text=True)
        assert "<script>alert" not in priv_html
        assert "&lt;img src=x onerror=alert(1)&gt;" in priv_html
        client.get("/logout")

        # Writer pode enviar felicitação em writers_only
        assert login_as("writer@elos.test").status_code == 200
        assert client.post(f"/spaces/{space_writers.slug}/wishes", json={"message": "Homenagem oficial!"}).status_code == 201
        client.get("/logout")

        # Seguidor aceite envia felicitação em space_fol
        assert login_as("fol@elos.test").status_code == 200
        w_resp = client.post(
            f"/spaces/{space_fol.slug}/wishes",
            data={"author": "Seguidor Dev", "role": "SRE", "message": "Muitos deploys felizes!"},
        )
        assert w_resp.status_code == 201
        wish_id = w_resp.get_json()["wish"]["id"]

        # Reações na felicitação: adicionar heart -> trocar para rocket -> remover rocket
        r1 = client.post(f"/api/wishes/{wish_id}/react", json={"reaction_type": "heart"})
        assert r1.status_code == 200
        assert r1.get_json()["my_reaction"] == "heart"
        assert r1.get_json()["likes"] == 1
        assert r1.get_json()["is_liked"] is True

        r2 = client.post(f"/api/wishes/like/{wish_id}", json={"reaction_type": "rocket"})
        assert r2.status_code == 200
        assert r2.get_json()["my_reaction"] == "rocket"
        assert r2.get_json()["likes"] == 1

        r3 = client.post(f"/api/wishes/{wish_id}/react", json={"reaction_type": "rocket"})
        assert r3.status_code == 200
        assert r3.get_json()["my_reaction"] is None
        assert r3.get_json()["likes"] == 0
        assert r3.get_json()["is_liked"] is False

        # Reação em wish de espaço privado SEM acesso -> 403!
        assert client.post(f"/api/wishes/{priv_wish['id']}/react", json={"reaction_type": "heart"}).status_code == 403

        # Não-dono não pode fixar wish -> 403
        assert client.post(f"/spaces/{space_fol.slug}/wishes/{wish_id}/pin").status_code == 403

        # Resposta à felicitação -> 201
        rep = client.post(
            f"/spaces/{space_fol.slug}/wishes/{wish_id}/reply",
            json={"content": "Obrigado pela mensagem!"},
        )
        assert rep.status_code == 201
        assert rep.get_json()["reply"]["content"] == "Obrigado pela mensagem!"
        client.get("/logout")

        # Dono fixa e desafixa wish; wish de outro espaço retorna 404
        assert login_as("host@elos.test").status_code == 200
        assert client.post(f"/spaces/{space_writers.slug}/wishes/{wish_id}/pin").status_code == 404
        pin1 = client.post(f"/spaces/{space_fol.slug}/wishes/{wish_id}/pin")
        assert pin1.status_code == 200
        assert pin1.get_json()["is_pinned"] is True
        pin2 = client.post(f"/spaces/{space_fol.slug}/wishes/{wish_id}/pin")
        assert pin2.status_code == 200
        assert pin2.get_json()["is_pinned"] is False
        client.get("/logout")

        # Outro membro não pode apagar wish alheio -> 403
        assert login_as("member@elos.test").status_code == 200
        assert client.post(f"/spaces/{space_fol.slug}/wishes/{wish_id}/delete").status_code == 403
        client.get("/logout")

        # Autor apaga o próprio wish -> 200
        assert login_as("fol@elos.test").status_code == 200
        assert client.delete(f"/spaces/{space_fol.slug}/wishes/{wish_id}").status_code == 200

    def test_terminal_builtin_custom_commands_privacy_and_crud(
        self, client, create_user, create_space, login_as
    ):
        owner = create_user(name="Term Host", email="thost@elos.test", username="thost_dev", tech_stack="Python,Rust")
        create_user(name="Outro Dev", email="tother@elos.test", username="tother_dev")
        pub_space = create_space(owner=owner, title="Terminal Público", visibility="public", is_featured=True)
        priv_space = create_space(owner=owner, title="Terminal Privado", visibility="private")

        # Comandos nativos no espaço público (guest)
        for cmd, expected_sub in (
            ("help", "Comandos disponíveis"),
            ("poetry", "Parabéns"),
            ("whoami", "@thost_dev"),
            ("stack", "Python"),
            ("stats", "Terminal Público"),
        ):
            r = client.post(f"/api/spaces/{pub_space.slug}/terminal", json={"command": cmd})
            assert r.status_code == 200
            assert r.get_json()["success"] is True
            assert expected_sub in r.get_json()["response"]

        # secret dispara confetti; clear retorna clear=True
        r_secret = client.post("/api/terminal", json={"space_slug": pub_space.slug, "command": "secret"})
        assert r_secret.status_code == 200
        assert r_secret.get_json().get("confetti") is True

        r_clear = client.post("/api/terminal", json={"command": "clear"})
        assert r_clear.status_code == 200
        assert r_clear.get_json().get("clear") is True

        # Espaço privado bloqueado sem convite (403) e permitido com convite (200)
        assert client.post(f"/api/spaces/{priv_space.slug}/terminal", json={"command": "help"}).status_code == 403
        ok_priv = client.post(
            f"/api/spaces/{priv_space.slug}/terminal",
            json={"command": "whoami", "invite_token": priv_space.invite_token},
        )
        assert ok_priv.status_code == 200
        assert "@thost_dev" in ok_priv.get_json()["response"]

        # Não-dono não pode adicionar comandos via terminal nem via CRUD -> 403
        assert login_as("tother@elos.test").status_code == 200
        assert (
            client.post(f"/api/spaces/{pub_space.slug}/terminal", json={"command": "add coffee Cafe pronto"}).status_code
            == 403
        )
        assert client.get(f"/api/spaces/{pub_space.slug}/terminal/commands").status_code == 403
        assert (
            client.post(
                f"/api/spaces/{pub_space.slug}/terminal/commands",
                json={"command": "coffee", "response": "Cafe"},
            ).status_code
            == 403
        )
        client.get("/logout")

        # Dono cria, executa, atualiza e remove comando personalizado (terminal e CRUD)
        assert login_as("thost@elos.test").status_code == 200
        add_r = client.post(
            f"/api/spaces/{pub_space.slug}/terminal",
            json={"command": "add deploy Zero downtime deploy concluido!"},
        )
        assert add_r.status_code == 200
        assert add_r.get_json()["success"] is True

        run_r = client.post(f"/api/spaces/{pub_space.slug}/terminal", json={"command": "deploy"})
        assert run_r.status_code == 200
        assert "Zero downtime" in run_r.get_json()["response"]

        # CRUD JSON usado pelo modal writer_modals.html
        upsert_r = client.post(
            f"/api/spaces/{pub_space.slug}/terminal/commands",
            json={"command": "coffee", "response": "Espresso duplo para o time!"},
        )
        assert upsert_r.status_code == 200
        assert any(c["command"] == "coffee" for c in upsert_r.get_json()["commands"])

        cmd_obj = TerminalCommand.query.filter_by(space_id=pub_space.id, command="coffee").first()
        assert cmd_obj is not None
        del_r = client.delete(f"/api/spaces/{pub_space.slug}/terminal/commands/{cmd_obj.id}")
        assert del_r.status_code == 200

        # Desativar terminal do espaço -> 403
        client.post(f"/spaces/{pub_space.slug}/settings", json={"terminal_enabled": False})
        assert client.post(f"/api/spaces/{pub_space.slug}/terminal", json={"command": "help"}).status_code == 403
