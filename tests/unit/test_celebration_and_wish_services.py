"""Testes unitários de CelebrationService, WishService e TerminalService."""

from __future__ import annotations

from pathlib import Path

from werkzeug.datastructures import FileStorage

from app.models import TerminalCommand, Wish
from app.services import (
    celebration_service,
    notification_service,
    terminal_service,
    wish_service,
)


class TestCelebrationService:
    """Valida criação, privacidade, galeria local e listagens de espaços."""

    def test_create_space_seeds_terminal_and_unique_slugs(self, app, create_user) -> None:
        owner = create_user(name="Sofia", email="sofia@elos.test", username="sofia")

        s1, err = celebration_service.create_space(
            owner,
            {
                "title": "<b>Deploy v2.0</b>",
                "subtitle": "Subtítulo limpo",
                "occasion_type": "launch",
                "event_date": "2026-11-29",
                "visibility": "public",
                "who_can_wish": "authenticated",
            },
        )
        assert err is None and s1 is not None
        assert s1.title == "Deploy v2.0"
        assert s1.slug == "deploy-v2-0"
        assert len(terminal_service.list_commands(s1.id)) >= 4

        s2, err = celebration_service.create_space(owner, {"title": "Deploy v2.0"})
        assert err is None and s2 is not None
        assert s2.slug == "deploy-v2-0-2"

        # Validações de campos inválidos
        bad, err = celebration_service.create_space(owner, {"title": "ab"})
        assert bad is None and err is not None
        bad, err = celebration_service.create_space(owner, {"title": "Ok Title", "visibility": "secret"})
        assert bad is None and err is not None
        bad, err = celebration_service.create_space(owner, {"title": "Ok Title", "event_date": "invalida"})
        assert bad is None and err is not None

    def test_access_control_matrix_view_edit_and_wish(
        self, app, create_user, create_follow, create_space
    ) -> None:
        owner = create_user(name="Dono", email="dono@elos.test", username="dono")
        follower = create_user(name="Seguidor", email="seg@elos.test", username="seguidor")
        pending_user = create_user(name="Pendente", email="pend@elos.test", username="pendente")
        stranger = create_user(name="Estranho", email="str@elos.test", username="estranho")
        writer = create_user(name="Writer", email="wr@elos.test", username="writer", role_slug="writer")
        admin = create_user(name="Admin", email="adm@elos.test", username="admin_u", role_slug="admin")

        create_follow(follower, owner, status="accepted")
        create_follow(pending_user, owner, status="pending")

        pub_space = create_space(owner, title="Espaço Público", slug="pub", visibility="public", is_featured=True)
        fol_space = create_space(
            owner,
            title="Só Seguidores",
            slug="fol",
            visibility="followers",
            who_can_wish="followers",
        )
        priv_space = create_space(
            owner,
            title="Privado VIP",
            slug="priv",
            visibility="private",
            who_can_wish="authenticated",
        )
        writers_space = create_space(
            owner,
            title="Só Escritores",
            slug="wronly",
            visibility="public",
            who_can_wish="writers_only",
        )

        # Visibilidade: público
        assert celebration_service.can_view_space(pub_space, None) is True
        assert celebration_service.can_view_space(pub_space, stranger) is True

        # Visibilidade: followers
        assert celebration_service.can_view_space(fol_space, None) is False
        assert celebration_service.can_view_space(fol_space, stranger) is False
        assert celebration_service.can_view_space(fol_space, pending_user) is False
        assert celebration_service.can_view_space(fol_space, follower) is True
        assert celebration_service.can_view_space(fol_space, owner) is True
        assert celebration_service.can_view_space(fol_space, admin) is True
        assert celebration_service.can_view_space(fol_space, stranger, invite_token=fol_space.invite_token) is True

        # Visibilidade: private
        assert celebration_service.can_view_space(priv_space, None) is False
        assert celebration_service.can_view_space(priv_space, follower) is False
        assert celebration_service.can_view_space(priv_space, stranger, invite_token="token-errado") is False
        assert celebration_service.can_view_space(priv_space, stranger, invite_token=priv_space.invite_token) is True
        assert celebration_service.can_view_space(priv_space, owner) is True
        assert celebration_service.can_view_space(priv_space, admin) is True

        # Edição: dono, admin e writer apenas em espaço em destaque
        assert celebration_service.can_edit_space(pub_space, owner) is True
        assert celebration_service.can_edit_space(pub_space, admin) is True
        assert celebration_service.can_edit_space(pub_space, writer) is True
        assert celebration_service.can_edit_space(fol_space, writer) is False
        assert celebration_service.can_edit_space(pub_space, follower) is False

        # Permissão de enviar felicitações (who_can_wish)
        assert celebration_service.can_wish_in_space(pub_space, None)[0] is False
        assert celebration_service.can_wish_in_space(pub_space, stranger)[0] is True
        assert celebration_service.can_wish_in_space(fol_space, follower)[0] is True
        assert celebration_service.can_wish_in_space(fol_space, stranger, invite_token=fol_space.invite_token)[0] is False
        assert celebration_service.can_wish_in_space(priv_space, stranger, invite_token=priv_space.invite_token)[0] is True
        assert celebration_service.can_wish_in_space(writers_space, follower)[0] is False
        assert celebration_service.can_wish_in_space(writers_space, writer)[0] is True
        assert celebration_service.can_wish_in_space(writers_space, owner)[0] is True

        # get_by_slug, get_featured_or_default_space e update_space_settings + arquivamento
        assert celebration_service.get_by_slug("PUB").id == pub_space.id
        assert celebration_service.get_featured_or_default_space().id == pub_space.id
        ok, _ = celebration_service.update_space_settings(fol_space, follower, {"title": "Hack"})
        assert ok is False
        ok, _ = celebration_service.update_space_settings(
            fol_space, owner, {"title": "Só Seguidores v2", "is_archived": True}
        )
        assert ok is True
        assert fol_space.title == "Só Seguidores v2"
        assert celebration_service.can_wish_in_space(fol_space, owner)[0] is False

    def test_welcome_gallery_special_invite_and_delete(
        self, app, create_user, create_space, sample_image_bytes
    ) -> None:
        owner = create_user(name="Ana", email="ana@elos.test", username="ana")
        other = create_user(name="Outro", email="outro@elos.test", username="outro")
        space = create_space(owner, title="Festa Dev", slug="festa-dev")
        upload_root = Path(app.config["UPLOAD_FOLDER"])

        # Não autorizado bloqueado
        ok, _, _ = celebration_service.update_welcome_section(
            space, other, title="Hack", content="Hack"
        )
        assert ok is False

        # Upload com append_images=True
        img1 = FileStorage(stream=sample_image_bytes("PNG"), filename="f1.png")
        ok, _, data = celebration_service.update_welcome_section(
            space,
            owner,
            title="Bem-vindos!",
            content="Foto 1",
            image_fit="cover",
            uploaded_files=[img1],
            append_images=True,
        )
        assert ok is True
        assert len(data["images_urls"]) == 1
        url1 = data["images_urls"][0]
        path1 = upload_root / url1.removeprefix("/static/uploads/")
        assert path1.is_file()

        # Upload segunda foto mantendo a primeira
        img2 = FileStorage(stream=sample_image_bytes("PNG"), filename="f2.png")
        ok, _, data = celebration_service.update_welcome_section(
            space,
            owner,
            title="Bem-vindos!",
            content="Foto 1 e 2",
            uploaded_files=[img2],
            append_images=True,
        )
        assert ok is True
        assert len(data["images_urls"]) == 2
        url2 = data["images_urls"][1]

        # Remover primeira foto elimina do JSON e do disco
        ok, _, remaining = celebration_service.delete_welcome_image(space, owner, url1)
        assert ok is True
        assert remaining == [url2]
        assert not path1.exists()

        # Substituir (append_images=False) remove foto antiga
        path2 = upload_root / url2.removeprefix("/static/uploads/")
        img3 = FileStorage(stream=sample_image_bytes("PNG"), filename="f3.png")
        ok, _, data = celebration_service.update_welcome_section(
            space,
            owner,
            title="Nova Capa",
            content="Substituída",
            uploaded_files=[img3],
            append_images=False,
        )
        assert ok is True
        assert len(data["images_urls"]) == 1
        url3 = data["images_urls"][0]
        assert not path2.exists()

        # Mensagem especial & token de convite
        ok, _ = celebration_service.update_special_message(
            space, owner, title="Poesia Dev", content="Linha 1\n\nLinha 2"
        )
        assert ok is True
        assert space.special_title == "Poesia Dev"

        old_token = space.invite_token
        ok, _, new_token = celebration_service.regenerate_invite_token(space, owner)
        assert ok is True and new_token is not None and new_token != old_token

        # Eliminar espaço remove galeria local do disco
        path3 = upload_root / url3.removeprefix("/static/uploads/")
        assert path3.is_file()
        ok, _ = celebration_service.delete_space(space, other)
        assert ok is False
        ok, _ = celebration_service.delete_space(space, owner)
        assert ok is True
        assert not path3.exists()

    def test_list_visible_spaces_enforces_privacy_scopes(
        self, app, create_user, create_follow, create_space
    ) -> None:
        alice = create_user(name="Alice", email="a@elos.test", username="alice")
        bob = create_user(name="Bob", email="b@elos.test", username="bob")
        carol = create_user(name="Carol", email="c@elos.test", username="carol")
        create_follow(alice, bob, status="accepted")

        create_space(bob, title="Bob Public", slug="bob-pub", visibility="public", occasion_type="birthday")
        create_space(bob, title="Bob Followers", slug="bob-fol", visibility="followers", occasion_type="launch")
        create_space(bob, title="Bob Private", slug="bob-priv", visibility="private")
        create_space(alice, title="Alice Private", slug="alice-priv", visibility="private")
        create_space(carol, title="Carol Public", slug="carol-pub", visibility="public")
        create_space(carol, title="Carol Followers", slug="carol-fol", visibility="followers")

        # explore -> APENAS públicos
        explore_slugs = {s.slug for s in celebration_service.list_visible_spaces(alice, scope="explore")["items"]}
        assert explore_slugs == {"bob-pub", "carol-pub"}

        # following -> próprios (todos) + seguidos (public + followers), NUNCA private de seguidos
        fol_slugs = {s.slug for s in celebration_service.list_visible_spaces(alice, scope="following")["items"]}
        assert fol_slugs == {"alice-priv", "bob-pub", "bob-fol"}

        # mine -> apenas próprios
        mine_slugs = {s.slug for s in celebration_service.list_visible_spaces(alice, scope="mine")["items"]}
        assert mine_slugs == {"alice-priv"}

        # owner_id -> respeita relação viewer -> owner
        bob_by_alice = {s.slug for s in celebration_service.list_visible_spaces(alice, owner_id=bob.id)["items"]}
        assert bob_by_alice == {"bob-pub", "bob-fol"}
        bob_by_anon = {s.slug for s in celebration_service.list_visible_spaces(None, owner_id=bob.id)["items"]}
        assert bob_by_anon == {"bob-pub"}
        bob_by_bob = {s.slug for s in celebration_service.list_visible_spaces(bob, owner_id=bob.id)["items"]}
        assert bob_by_bob == {"bob-pub", "bob-fol", "bob-priv"}

        # Filtros por ocasião e pesquisa
        filtered = celebration_service.list_visible_spaces(
            alice, scope="following", occasion_type="launch", search="Followers"
        )
        assert [s.slug for s in filtered["items"]] == ["bob-fol"]


class TestWishService:
    """Valida felicitações, reações toggle/switch, pin, remoção e respostas."""

    def test_wish_lifecycle_reactions_pin_replies_and_delete(
        self, app, db, create_user, create_space
    ) -> None:
        owner = create_user(name="Anfitrião", email="host@elos.test", username="host")
        guest = create_user(name="Convidado", email="guest@elos.test", username="guest")
        mentioned = create_user(name="Mencionado", email="ment@elos.test", username="ment")
        other = create_user(name="Outro", email="other@elos.test", username="other")
        space = create_space(owner, title="Deploy Aniversário", slug="deploy-bday")

        raw_code = "if x < 10 and y > 0:\n    print('Parabéns!')"
        w1, err = wish_service.create_wish(
            space,
            guest,
            message="<b>Parabéns!</b> Olá @ment!",
            code_snippet=raw_code,
        )
        assert err is None and w1 is not None
        assert w1.message == "Parabéns! Olá @ment!"
        assert w1.code_snippet == raw_code
        assert notification_service.count_unread(owner.id) == 1
        assert notification_service.count_unread(mentioned.id) == 1

        w2, err = wish_service.create_wish(space, other, message="Segundo recado!")
        assert err is None and w2 is not None

        # Reações: inválida bloqueada; adicionar -> trocar -> remover (toggle)
        ok, _, _ = wish_service.react_to_wish(w1.id, reaction_type="invalid", user_id=owner.id)
        assert ok is False

        ok, _, rdata = wish_service.react_to_wish(w1.id, reaction_type="heart", user_id=owner.id)
        assert ok is True and rdata["reacted"] is True and rdata["likes"] == 1 and rdata["my_reaction"] == "heart"

        ok, _, rdata = wish_service.react_to_wish(w1.id, reaction_type="rocket", user_id=owner.id)
        assert ok is True and rdata["reacted"] is True and rdata["likes"] == 1 and rdata["my_reaction"] == "rocket"

        # Visitante anónimo reage por IP independentemente
        ok, _, rdata = wish_service.react_to_wish(w1.id, reaction_type="party", client_ip="127.0.0.10")
        assert ok is True and rdata["likes"] == 2
        assert rdata["reaction_counts"] == {"rocket": 1, "party": 1}

        # Toggle OFF do owner
        ok, _, rdata = wish_service.react_to_wish(w1.id, reaction_type="rocket", user_id=owner.id)
        assert ok is True and rdata["reacted"] is False and rdata["likes"] == 1

        # Pin: guest bloqueado, owner permitido; fixado aparece primeiro
        ok, _, _ = wish_service.toggle_pin_wish(w1.id, guest)
        assert ok is False
        ok, _, is_pinned = wish_service.toggle_pin_wish(w1.id, owner)
        assert ok is True and is_pinned is True

        listed = wish_service.list_wishes_for_space(space.id, client_ip="127.0.0.10")
        assert [item["id"] for item in listed] == [w1.id, w2.id]
        assert listed[0]["my_reaction"] == "party"
        assert listed[0]["is_liked"] is True

        # Resposta notifica autor da felicitação e anfitrião
        reply, err = wish_service.add_reply(w1.id, other, "Concordo plenamente!")
        assert err is None and reply is not None
        assert notification_service.count_unread(guest.id) == 1

        # Resposta em espaço privado exige invite_token
        priv = create_space(owner, title="Privado Resposta", slug="priv-resp", visibility="private")
        pw, err = wish_service.create_wish(priv, owner, message="Nota privada")
        assert err is None and pw is not None
        rep_denied, err = wish_service.add_reply(pw.id, other, "Sem convite")
        assert rep_denied is None and err is not None
        rep_ok, err = wish_service.add_reply(
            pw.id, other, "Com convite!", invite_token=priv.invite_token
        )
        assert err is None and rep_ok is not None

        # Remoção: outro utilizador bloqueado, autor permitido
        ok, _ = wish_service.delete_wish(w1.id, other)
        assert ok is False
        ok, _ = wish_service.delete_wish(w1.id, guest)
        assert ok is True
        assert db.session.get(Wish, w1.id) is None


class TestTerminalService:
    """Valida comandos nativos, CRUD personalizado e permissões do terminal."""

    def test_builtin_and_custom_commands_with_permissions(
        self, app, create_user, create_space
    ) -> None:
        owner = create_user(
            name="Linus Dev",
            email="linus@elos.test",
            username="linus",
            headline="Kernel Architect",
            tech_stack="C,Python,Linux",
        )
        visitor = create_user(name="Visitante", email="vis@elos.test", username="vis")
        admin = create_user(name="Admin", email="adm@elos.test", username="adm", role_slug="admin")

        space = create_space(owner, title="Aniversário Kernel", slug="kernel-bday")
        create_space(owner, title="Segredo Privado", slug="kernel-priv", visibility="private")

        # Built-ins
        assert terminal_service.execute_command(space, "clear")["clear"] is True
        assert "Linus Dev" in terminal_service.execute_command(space, "whoami")["response"]
        assert "Python" in terminal_service.execute_command(space, "stack")["response"]
        assert "Aniversário Kernel" in terminal_service.execute_command(space, "stats")["response"]
        assert "Parabéns" in terminal_service.execute_command(space, "poetry")["response"]
        assert terminal_service.execute_command(space, "secret")["confetti"] is True
        assert terminal_service.execute_command(space, "naoexiste")["success"] is False

        # celebrations oculta espaço privado para visitante mas mostra para dono
        vis_celeb = terminal_service.execute_command(space, "celebrations", actor=visitor)["response"]
        assert "kernel-bday" in vis_celeb
        assert "kernel-priv" not in vis_celeb
        own_celeb = terminal_service.execute_command(space, "celebrations", actor=owner)["response"]
        assert "kernel-priv" in own_celeb

        # list mostra dica de gestão apenas para quem tem permissão
        assert "add <cmd>" not in terminal_service.execute_command(space, "list", actor=visitor)["response"]
        assert "add <cmd>" in terminal_service.execute_command(space, "list", actor=owner)["response"]

        # Visitante bloqueado em add/edit/delete
        assert terminal_service.execute_command(space, "add cafe Expresso pronto!", actor=visitor)["success"] is False
        assert terminal_service.execute_command(space, "edit poetry Hacked", actor=visitor)["success"] is False
        assert terminal_service.execute_command(space, "delete status", actor=visitor)["success"] is False

        # Comandos reservados bloqueados mesmo para dono
        for reserved in ("clear", "help", "list", "whoami", "stack", "stats", "celebrations"):
            assert terminal_service.execute_command(space, f"add {reserved} x", actor=owner)["success"] is False
            assert terminal_service.execute_command(space, f"edit {reserved} x", actor=owner)["success"] is False
            assert terminal_service.execute_command(space, f"delete {reserved}", actor=owner)["success"] is False

        # Dono cria, executa, edita e remove comando personalizado
        assert terminal_service.execute_command(space, "add cafe Café compilado!", actor=owner)["success"] is True
        assert terminal_service.execute_command(space, "cafe")["response"] == "Café compilado!"
        assert terminal_service.execute_command(space, "edit cafe Café 2.0!", actor=admin)["success"] is True
        assert terminal_service.execute_command(space, "cafe")["response"] == "Café 2.0!"
        assert terminal_service.execute_command(space, "delete cafe", actor=owner)["success"] is True
        assert TerminalCommand.query.filter_by(space_id=space.id, command="cafe").first() is None

        # edit poetry atualiza space.special_content
        res = terminal_service.execute_command(space, "edit poetry Novo poema em produção!", actor=owner)
        assert res["success"] is True
        assert space.special_content == "Novo poema em produção!"
        assert terminal_service.execute_command(space, "poetry")["response"] == "Novo poema em produção!"
