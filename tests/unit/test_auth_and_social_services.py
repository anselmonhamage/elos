"""Testes unitários de AuthService, UserService, FollowService e NotificationService."""

from __future__ import annotations

from datetime import date
from io import BytesIO
from pathlib import Path

from werkzeug.datastructures import FileStorage

from app.models import Follow, Notification
from app.services import (
    auth_service,
    follow_service,
    notification_service,
    user_service,
)


class TestAuthService:
    """Valida registo, unicidade, autenticação por e-mail/@username e troca de senha."""

    def test_register_user_assigns_role_and_sanitizes(self, app) -> None:
        user, err = auth_service.register_user(
            name="<b>Ana Silva</b>",
            email="  ANA@Elos.Dev ",
            password="Password123!",
            headline="<script>x()</script>Backend Python",
        )
        assert err is None
        assert user is not None
        assert user.name == "Ana Silva"
        assert user.email == "ana@elos.dev"
        assert user.username == "anasilva"
        assert user.headline == "Backend Python"
        assert user.has_role("user") is True

    def test_generate_unique_username_handles_short_and_collisions(self, app, create_user) -> None:
        short_uname = auth_service.generate_unique_username("A")
        assert len(short_uname) >= 3

        create_user(name="Ana", email="ana1@elos.test", username="ana")
        create_user(name="Ana", email="ana2@elos.test", username="ana1")
        assert auth_service.generate_unique_username("Ana") == "ana2"

    def test_register_rejects_duplicates_and_invalid_fields(self, app, create_user) -> None:
        create_user(name="Bruno", email="bruno@elos.test", username="brunodev")

        u, err = auth_service.register_user(
            name="Outro",
            email="BRUNO@elos.test",
            password="Password123!",
        )
        assert u is None and err is not None and "e-mail" in err.lower()

        u, err = auth_service.register_user(
            name="Outro",
            email="novo@elos.test",
            password="Password123!",
            username="@brunodev",
        )
        assert u is None and err is not None and "username" in err.lower()

        u, err = auth_service.register_user(name="Outro", email="ok@elos.test", password="123")
        assert u is None and err is not None

        u, err = auth_service.register_user(name="X", email="ok@elos.test", password="Password123!")
        assert u is None and err is not None

    def test_authenticate_by_email_username_and_blocks_inactive(self, app, db, create_user) -> None:
        user = create_user(
            name="Carla Dev",
            email="carla@elos.test",
            username="carladev",
            password="MySecret99!",
        )

        auth_u, err = auth_service.authenticate("CARLA@elos.test", "MySecret99!")
        assert err is None and auth_u is not None and auth_u.id == user.id

        auth_u, err = auth_service.authenticate("carladev", "MySecret99!")
        assert err is None and auth_u is not None and auth_u.id == user.id

        auth_u, err = auth_service.authenticate("@carladev", "MySecret99!")
        assert err is None and auth_u is not None and auth_u.id == user.id

        auth_u, err = auth_service.authenticate("carladev", "Errada123!")
        assert auth_u is None and err is not None

        user.is_active_account = False
        db.session.commit()
        auth_u, err = auth_service.authenticate("carladev", "MySecret99!")
        assert auth_u is None and err is not None and ("suspensa" in err.lower() or "inativa" in err.lower())

    def test_change_password(self, app, create_user) -> None:
        user = create_user(email="pw@elos.test", username="pwuser", password="OldPassword1!")

        ok, _ = auth_service.change_password(user, "WrongOld!", "NewPassword2!")
        assert ok is False

        ok, _ = auth_service.change_password(user, "OldPassword1!", "123")
        assert ok is False

        ok, _ = auth_service.change_password(user, "OldPassword1!", "OldPassword1!")
        assert ok is False

        ok, _ = auth_service.change_password(user, "OldPassword1!", "NewPassword2!")
        assert ok is True
        assert user.check_password("NewPassword2!") is True


class TestUserService:
    """Valida perfil técnico, avatar local, pesquisa, sugestões e aniversários."""

    def test_update_profile_sanitizes_validates_and_replaces_avatar(
        self, app, create_user, sample_image_bytes
    ) -> None:
        other = create_user(name="Outro", email="outro@elos.test", username="ocupado")
        user = create_user(name="Diogo", email="diogo@elos.test", username="diogo")

        # Username duplicado deve falhar
        ok, err = user_service.update_profile(user, {"username": other.username})
        assert ok is False and "uso" in err.lower()

        # Dia/mês inválido deve falhar sem alterar registo
        ok, _ = user_service.update_profile(user, {"birthday_day": 30, "birthday_month": 2})
        assert ok is False
        ok, _ = user_service.update_profile(user, {"birthday_day": 35})
        assert ok is False

        # Atualização completa com avatar válido e XSS/URL malicioso sanitizados
        avatar1 = FileStorage(stream=sample_image_bytes("PNG"), filename="a1.png")
        ok, msg = user_service.update_profile(
            user,
            {
                "name": "<i>Diogo Martins</i>",
                "username": "@diogo_m",
                "headline": "Staff Engineer",
                "bio": "Linha 1\n\n<script>alert(1)</script>Linha 2",
                "location": "Lisboa",
                "tech_stack": "Python, flask, Python, Docker",
                "github_url": "github.com/diogo",
                "linkedin_url": "javascript:alert(1)",
                "website_url": "https://diogo.dev",
                "birthday_day": 29,
                "birthday_month": 2,
                "is_private_account": True,
            },
            profile_image_file=avatar1,
        )
        assert ok is True, msg
        assert user.name == "Diogo Martins"
        assert user.username == "diogo_m"
        assert user.bio == "Linha 1\n\nLinha 2"
        assert user.tech_stack == "Python,flask,Docker"
        assert user.github_url == "https://github.com/diogo"
        assert user.linkedin_url is None
        assert user.website_url == "https://diogo.dev"
        assert user.birthday_day == 29 and user.birthday_month == 2
        assert user.is_private_account is True
        first_avatar = user.profile_image
        assert first_avatar is not None

        upload_root = Path(app.config["UPLOAD_FOLDER"])
        first_path = upload_root / first_avatar.removeprefix("/static/uploads/")
        assert first_path.is_file()

        # Novo upload remove o avatar anterior do disco
        avatar2 = FileStorage(stream=sample_image_bytes("JPEG"), filename="a2.jpg")
        ok, _ = user_service.update_profile(user, {}, profile_image_file=avatar2)
        assert ok is True
        assert user.profile_image != first_avatar
        assert not first_path.exists()

        # Upload corrompido falha sem alterar avatar atual
        bad_avatar = FileStorage(stream=BytesIO(b"not-an-image"), filename="bad.png")
        current_avatar = user.profile_image
        ok, _ = user_service.update_profile(user, {}, profile_image_file=bad_avatar)
        assert ok is False
        assert user.profile_image == current_avatar

    def test_delete_account_cleans_local_avatar(self, app, create_user, sample_image_bytes) -> None:
        user = create_user(email="del@elos.test", username="deluser")
        avatar = FileStorage(stream=sample_image_bytes("PNG"), filename="del.png")
        ok, _ = user_service.update_profile(user, {}, profile_image_file=avatar)
        assert ok is True
        avatar_url = user.profile_image
        assert avatar_url is not None

        avatar_path = Path(app.config["UPLOAD_FOLDER"]) / avatar_url.removeprefix("/static/uploads/")
        assert avatar_path.is_file()

        user_id = user.id
        ok, _ = user_service.delete_account(user)
        assert ok is True
        assert user_service.get_by_id(user_id) is None
        assert not avatar_path.exists()

    def test_search_suggested_and_active_step(self, app, create_user, create_follow) -> None:
        alice = create_user(
            name="Alice Rust",
            email="alice@elos.test",
            username="alice",
            headline="Systems Dev",
            tech_stack="Rust,Linux",
        )
        bob = create_user(
            name="Bob Flask",
            email="bob@elos.test",
            username="bob",
            headline="Backend Python",
            tech_stack="Python,Flask",
        )
        carol = create_user(
            name="Carol Private",
            email="carol@elos.test",
            username="carol",
            tech_stack="Go,Kubernetes",
            is_private_account=True,
        )
        dave = create_user(
            name="Dave Popular",
            email="dave@elos.test",
            username="dave",
            tech_stack="TypeScript,Node",
        )

        # Dave tem 2 seguidores, Carol tem 1 pedido pendente de Alice, Alice já segue Bob
        create_follow(alice, bob, status="accepted")
        create_follow(alice, carol, status="pending")
        create_follow(bob, dave, status="accepted")
        create_follow(carol, dave, status="accepted")

        assert [u.username for u in user_service.search_users("rust")] == ["alice"]
        assert [u.username for u in user_service.search_users("python", exclude_user_id=alice.id)] == ["bob"]
        assert [u.username for u in user_service.search_users("rust", exclude_user_id=alice.id)] == []
        assert user_service.get_by_username("@ALICE").id == alice.id
        assert user_service.get_by_email("ALICE@elos.test").id == alice.id

        suggestions = user_service.get_suggested_devs(alice.id, limit=5)
        usernames = [s["username"] for s in suggestions]
        assert "alice" not in usernames
        assert "bob" not in usernames
        assert usernames[0] == "dave"
        assert suggestions[0]["followers_count"] == 2
        assert suggestions[0]["relationship_status"] == "none"

        carol_entry = next(s for s in suggestions if s["username"] == "carol")
        assert carol_entry["relationship_status"] == "pending"

        assert user_service.update_active_step(alice, 3) is True
        assert alice.active_step == 3
        assert user_service.update_active_step(alice, 0) is False
        assert user_service.update_active_step(alice, 5) is False
        assert user_service.update_active_step(alice, True) is False

    def test_upcoming_birthdays_handles_dec_to_jan_year_wrap(
        self, app, create_user, create_follow
    ) -> None:
        viewer = create_user(
            name="Viewer",
            email="v@elos.test",
            username="viewer",
            birthday_month=12,
            birthday_day=20,
        )
        dec_friend = create_user(
            name="Natal Dev",
            email="natal@elos.test",
            username="natal",
            birthday_month=12,
            birthday_day=25,
        )
        jan_friend = create_user(
            name="AnoNovo Dev",
            email="jan@elos.test",
            username="jan_dev",
            birthday_month=1,
            birthday_day=5,
        )
        far_friend = create_user(
            name="Longe Dev",
            email="longe@elos.test",
            username="longe",
            birthday_month=3,
            birthday_day=10,
        )
        unfollowed = create_user(
            name="Estranho",
            email="estranho@elos.test",
            username="estranho",
            birthday_month=12,
            birthday_day=22,
        )
        pending_dev = create_user(
            name="Pendente",
            email="pendente@elos.test",
            username="pendente",
            birthday_month=12,
            birthday_day=23,
            is_private_account=True,
        )

        create_follow(viewer, dec_friend, status="accepted")
        create_follow(viewer, jan_friend, status="accepted")
        create_follow(viewer, far_friend, status="accepted")
        create_follow(viewer, pending_dev, status="pending")
        assert unfollowed.id is not None

        upcoming = user_service.get_upcoming_birthdays(
            viewer.id,
            days_ahead=30,
            reference_date=date(2026, 12, 20),
        )
        assert [b["username"] for b in upcoming] == ["viewer", "natal", "jan_dev"]
        assert [b["days_until"] for b in upcoming] == [0, 5, 16]
        assert upcoming[0]["is_today"] is True
        assert upcoming[2]["next_birthday"] == "2027-01-05"

        # 29 de fevereiro funciona com segurança em ano não bissexto
        leap_dev = create_user(
            name="Leap Dev",
            email="leap@elos.test",
            username="leap",
            birthday_month=2,
            birthday_day=29,
        )
        create_follow(viewer, leap_dev, status="accepted")
        feb_upcoming = user_service.get_upcoming_birthdays(
            viewer.id,
            days_ahead=15,
            reference_date=date(2026, 2, 20),
        )
        assert [b["username"] for b in feb_upcoming] == ["leap"]
        assert feb_upcoming[0]["next_birthday"] == "2026-02-28"


class TestFollowAndNotificationServices:
    """Valida grafo social (público vs privado) e notificações com menções."""

    def test_follow_public_and_private_flows_with_notifications(self, app, create_user) -> None:
        alice = create_user(name="Alice", email="a@elos.test", username="alice")
        bob = create_user(name="Bob", email="b@elos.test", username="bob")
        carol = create_user(
            name="Carol",
            email="c@elos.test",
            username="carol",
            is_private_account=True,
        )

        # Não pode seguir a si mesmo
        ok, _, status = follow_service.follow_user(alice, alice)
        assert ok is False and status is None

        # Seguir conta pública -> accepted imediato + notificação
        ok, _, status = follow_service.follow_user(alice, bob)
        assert ok is True and status == "accepted"
        assert follow_service.is_following(alice.id, bob.id) is True
        assert follow_service.get_relationship_status(alice.id, bob.id) == "following"
        assert follow_service.get_relationship_status(alice.id, alice.id) == "self"
        assert notification_service.count_unread(bob.id) == 1

        # Repetir follow retorna de forma idempotente sem duplicar
        ok, _, status = follow_service.follow_user(alice, bob)
        assert ok is True and status == "accepted"
        assert Follow.query.filter_by(follower_id=alice.id, followed_id=bob.id).count() == 1

        # Seguir conta privada -> pending + follow_request com reference_id
        ok, _, status = follow_service.follow_user(alice, carol)
        assert ok is True and status == "pending"
        assert follow_service.is_following(alice.id, carol.id) is False
        assert follow_service.get_relationship_status(alice.id, carol.id) == "pending"
        pending = follow_service.list_pending_requests(carol.id)
        assert len(pending) == 1
        req_id = pending[0].id

        carol_notifs = notification_service.list_for_user(carol.id)
        assert len(carol_notifs) == 1
        assert carol_notifs[0].notif_type == "follow_request"
        assert carol_notifs[0].reference_id == req_id

        # Outro utilizador não pode aprovar pedido de Carol
        ok, _ = follow_service.respond_to_request(bob.id, req_id, accept=True)
        assert ok is False

        # Carol aceita pedido -> accepted + notificação follow_accepted para Alice
        ok, _ = follow_service.respond_to_request(carol.id, req_id, accept=True)
        assert ok is True
        assert follow_service.is_following(alice.id, carol.id) is True
        alice_notifs = notification_service.list_for_user(alice.id)
        assert any(n.notif_type == "follow_accepted" for n in alice_notifs)

        # Contadores e listagens
        counts = follow_service.get_counts(alice.id)
        assert counts == {"followers": 0, "following": 2, "pending_requests": 0}
        assert set(follow_service.get_following_ids(alice.id)) == {bob.id, carol.id}
        assert [u.id for u in follow_service.list_followers(bob.id)] == [alice.id]
        assert len(follow_service.list_following(alice.id)) == 2

        # Rejeitar pedido pendente remove relação
        ok, _, status = follow_service.follow_user(bob, carol)
        assert ok is True and status == "pending"
        bob_req = follow_service.list_pending_requests(carol.id)[0]
        ok, _ = follow_service.respond_to_request(carol.id, bob_req.id, accept=False)
        assert ok is True
        assert follow_service.get_relationship_status(bob.id, carol.id) == "none"

        # Unfollow
        ok, _ = follow_service.unfollow_user(alice.id, bob.id)
        assert ok is True
        assert follow_service.is_following(alice.id, bob.id) is False
        ok, _ = follow_service.unfollow_user(alice.id, bob.id)
        assert ok is False

    def test_notifications_mentions_and_read_marking(self, app, create_user) -> None:
        alice = create_user(name="Alice", email="a@elos.test", username="alice")
        bob = create_user(name="Bob", email="b@elos.test", username="bob")
        carol = create_user(name="Carol", email="c@elos.test", username="carol")

        # Auto-notificação é ignorada
        assert (
            notification_service.create_notification(
                recipient_id=alice.id,
                actor_id=alice.id,
                notif_type="info",
                title="Self",
                message="Ignored",
            )
            is None
        )

        # Menções notificam apenas utilizadores válidos excluindo autor
        count = notification_service.notify_mentions(
            "Parabéns @bob, @carol, @alice e @inexistente!",
            actor=alice,
            link_url="/community",
            context_label="um post",
        )
        assert count == 2
        assert notification_service.count_unread(bob.id) == 1
        assert notification_service.count_unread(carol.id) == 1
        assert notification_service.count_unread(alice.id) == 0

        # Criar segunda notificação para Bob e testar mark_as_read individual e global
        n2 = notification_service.create_notification(
            recipient_id=bob.id,
            actor_id=carol.id,
            notif_type="wish",
            title="<b>Nova</b>",
            message="Mensagem limpa",
            link_url="javascript:alert(1)",
        )
        assert n2 is not None
        assert n2.title == "Nova"
        assert n2.link_url is None
        assert notification_service.count_unread(bob.id) == 2

        # Carol não consegue marcar notificação do Bob
        assert notification_service.mark_as_read(carol.id, notification_id=n2.id) == 0
        # Bob marca uma notificação específica
        assert notification_service.mark_as_read(bob.id, notification_id=n2.id) == 1
        assert notification_service.count_unread(bob.id) == 1
        assert len(notification_service.list_for_user(bob.id, unread_only=True)) == 1

        # Bob marca todas as restantes
        assert notification_service.mark_as_read(bob.id) == 1
        assert notification_service.count_unread(bob.id) == 0
        assert Notification.query.filter_by(recipient_id=bob.id, is_read=True).count() == 2
