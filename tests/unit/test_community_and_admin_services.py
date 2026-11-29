"""Testes unitários de CommunityService e AdminService."""

from __future__ import annotations

from app.models import AppSetting, DevPost
from app.services import (
    admin_service,
    auth_service,
    community_service,
    follow_service,
    notification_service,
)


class TestCommunityService:
    """Valida publicações técnicas, isolamento de privacidade, reações, favoritos, comentários e tags."""

    def test_create_post_sanitizes_preserves_code_and_notifies_mentions(
        self, app, create_user, create_space
    ) -> None:
        alice = create_user(name="Alice", email="a@elos.test", username="alice")
        bob = create_user(name="Bob", email="b@elos.test", username="bob")
        pub_space = create_space(alice, title="Lançamento Elos", slug="lancamento-elos", visibility="public")
        priv_space = create_space(bob, title="Privado Bob", slug="priv-bob", visibility="private")

        raw_code = "def greet(a, b):\n    return a < b and b > 0"
        post, err = community_service.create_post(
            alice,
            {
                "post_type": "snippet",
                "title": "<b>Dica Python</b> para @bob",
                "body": "Confere este padrão limpo <script>x()</script>",
                "code_snippet": raw_code,
                "code_language": "Python",
                "tags": "#Python, flask; self-hosted, python",
                "visibility": "public",
                "celebration_space_slug": pub_space.slug,
            },
        )
        assert err is None and post is not None
        assert post.title == "Dica Python para @bob"
        assert post.body == "Confere este padrão limpo"
        assert post.code_snippet == raw_code
        assert post.code_language == "python"
        assert post.tags_list == ["python", "flask", "self-hosted"]
        assert post.celebration_space_id == pub_space.id
        assert notification_service.count_unread(bob.id) == 1

        # Associar espaço privado inacessível falha
        bad, err = community_service.create_post(
            alice,
            {
                "title": "Tentativa",
                "body": "Corpo válido",
                "celebration_space_slug": priv_space.slug,
            },
        )
        assert bad is None and err is not None

    def test_feed_privacy_filters_bookmarks_and_trending_tags(
        self, app, create_user, create_follow, create_post
    ) -> None:
        alice = create_user(name="Alice", email="a@elos.test", username="alice")
        bob = create_user(name="Bob", email="b@elos.test", username="bob")
        carol = create_user(name="Carol", email="c@elos.test", username="carol")
        create_follow(alice, bob, status="accepted")
        create_follow(alice, carol, status="pending")

        p_bob_pub = create_post(bob, title="Bob Public", visibility="public", tags="python,docker", post_type="release")
        p_bob_fol = create_post(bob, title="Bob Secret Followers", visibility="followers", tags="secreto,docker")
        p_carol_pub = create_post(carol, title="Carol Public", visibility="public", tags="py,linux", post_type="snippet")
        p_carol_fol = create_post(carol, title="Carol Followers Only", visibility="followers", tags="privado")
        p_alice_fol = create_post(alice, title="Alice Own Followers", visibility="followers", tags="python")

        # can_view_post rigoroso
        assert community_service.can_view_post(p_bob_fol, alice) is True
        assert community_service.can_view_post(p_bob_fol, carol) is False
        assert community_service.can_view_post(p_bob_fol, None) is False
        assert community_service.can_view_post(p_carol_fol, alice) is False  # pending não dá acesso

        # explore -> exclusivamente públicos
        explore = community_service.list_feed(alice, scope="explore")
        assert {p["id"] for p in explore["items"]} == {p_bob_pub.id, p_carol_pub.id}

        # following -> próprios + seguidos aceites (public & followers); anónimo recebe lista vazia
        following = community_service.list_feed(alice, scope="following")
        assert {p["id"] for p in following["items"]} == {p_alice_fol.id, p_bob_pub.id, p_bob_fol.id}
        assert community_service.list_feed(None, scope="following")["items"] == []

        # author_id respeita relação viewer -> autor
        assert {p["id"] for p in community_service.list_feed(alice, author_id=bob.id)["items"]} == {
            p_bob_pub.id,
            p_bob_fol.id,
        }
        assert {p["id"] for p in community_service.list_feed(carol, author_id=bob.id)["items"]} == {
            p_bob_pub.id
        }
        assert {p["id"] for p in community_service.list_feed(bob, author_id=bob.id)["items"]} == {
            p_bob_pub.id,
            p_bob_fol.id,
        }

        # Filtro de tag exata ("py" não deve retornar "python")
        by_tag_py = community_service.list_feed(alice, scope="explore", tag="py")
        assert [p["id"] for p in by_tag_py["items"]] == [p_carol_pub.id]

        # Filtro por tipo e pesquisa
        by_search = community_service.list_feed(alice, scope="explore", post_type="release", search="Bob")
        assert [p["id"] for p in by_search["items"]] == [p_bob_pub.id]

        # Trending tags contabiliza APENAS posts públicos (não vaza tags de followers!)
        trending = community_service.get_trending_tags(limit=10)
        tag_counts = {item["tag"]: item["count"] for item in trending}
        assert "secreto" not in tag_counts
        assert "privado" not in tag_counts
        assert tag_counts == {"docker": 1, "linux": 1, "py": 1, "python": 1}

        # Bookmarks respeitam revogação de acesso após unfollow
        ok, _, saved = community_service.toggle_bookmark(p_bob_fol.id, alice)
        assert ok is True and saved is True
        ok, _, _ = community_service.toggle_bookmark(p_carol_fol.id, alice)
        assert ok is False  # inacessível

        bm_before = community_service.list_feed(alice, scope="bookmarks")
        assert [p["id"] for p in bm_before["items"]] == [p_bob_fol.id]
        assert bm_before["items"][0]["is_bookmarked"] is True

        follow_service.unfollow_user(alice.id, bob.id)
        bm_after = community_service.list_feed(alice, scope="bookmarks")
        assert bm_after["items"] == []

    def test_reactions_comments_and_deletions(
        self, app, db, create_user, create_post
    ) -> None:
        author = create_user(name="Autor", email="au@elos.test", username="autor")
        reader = create_user(name="Leitor", email="le@elos.test", username="leitor")
        other = create_user(name="Outro", email="ot@elos.test", username="outro")
        admin = create_user(name="Admin", email="ad@elos.test", username="adm_c", role_slug="admin")
        post = create_post(author, title="Post Teste", visibility="public")

        # Reações
        ok, _, _ = community_service.toggle_reaction(post.id, reader, "invalida")
        assert ok is False

        ok, _, rdata = community_service.toggle_reaction(post.id, reader, "rocket")
        assert ok is True and rdata["reacted"] is True and rdata["likes_count"] == 1
        assert notification_service.count_unread(author.id) == 1

        # Trocar reação mantém likes_count=1 e não duplica notificação
        ok, _, rdata = community_service.toggle_reaction(post.id, reader, "fire")
        assert ok is True and rdata["my_reaction"] == "fire" and rdata["likes_count"] == 1
        assert notification_service.count_unread(author.id) == 1

        # Toggle OFF remove reação
        ok, _, rdata = community_service.toggle_reaction(post.id, reader, "fire")
        assert ok is True and rdata["reacted"] is False and rdata["likes_count"] == 0

        # Comentários e menções
        comment, err = community_service.add_comment(post.id, reader, "Excelente @outro!")
        assert err is None and comment is not None
        assert post.comments_count == 1
        assert notification_service.count_unread(other.id) == 1

        # Outro utilizador não pode apagar comentário do leitor, mas autor do post pode
        ok, _ = community_service.delete_comment(comment.id, other)
        assert ok is False
        ok, _ = community_service.delete_comment(comment.id, author)
        assert ok is True
        assert post.comments_count == 0

        # Remoção de publicação: leitor bloqueado, admin permitido
        ok, _ = community_service.delete_post(post.id, reader)
        assert ok is False
        ok, _ = community_service.delete_post(post.id, admin)
        assert ok is True
        assert db.session.get(DevPost, post.id) is None


class TestAdminService:
    """Valida métricas, RBAC, suspensão de contas, terminal global e destaques."""

    def test_metrics_users_roles_suspension_terminal_and_featured(
        self, app, db, create_user, create_follow, create_space, create_post
    ) -> None:
        admin1 = create_user(name="Admin Um", email="a1@elos.test", username="admin1", role_slug="admin")
        admin2 = create_user(name="Admin Dois", email="a2@elos.test", username="admin2", role_slug="admin")
        member = create_user(name="Membro Dev", email="mem@elos.test", username="membro")

        create_follow(member, admin1, status="accepted")
        pub_space = create_space(member, title="Espaço Público", slug="adm-pub", visibility="public")
        priv_space = create_space(member, title="Espaço Privado", slug="adm-priv", visibility="private")
        create_post(member, title="Post Métricas", visibility="public")

        metrics = admin_service.get_platform_metrics()
        assert metrics["total_users"] == 3
        assert metrics["active_users"] == 3
        assert metrics["total_spaces"] == 2
        assert metrics["public_spaces"] == 1
        assert metrics["total_posts"] == 1
        assert metrics["total_follows"] == 1
        assert metrics["global_terminal_enabled"] is True

        # Listagem administrativa com pesquisa
        users_all = admin_service.list_users()
        assert len(users_all) == 3
        users_filtered = admin_service.list_users(search="membro")
        assert len(users_filtered) == 1
        assert users_filtered[0]["email"] == "mem@elos.test"
        assert users_filtered[0]["spaces_count"] == 2
        assert users_filtered[0]["posts_count"] == 1

        # Toggle writer role
        ok, _, data = admin_service.toggle_writer_role(member.id)
        assert ok is True and data["is_writer"] is True and "writer" in data["roles"]
        ok, _, data = admin_service.toggle_writer_role(member.id)
        assert ok is True and data["is_writer"] is False and "writer" not in data["roles"]
        assert admin_service.toggle_writer_role(99999)[0] is False

        # Toggle user active: bloqueia auto-suspensão e outro admin
        assert admin_service.toggle_user_active(admin1.id, actor_id=admin1.id)[0] is False
        assert admin_service.toggle_user_active(admin2.id, actor_id=admin1.id)[0] is False

        ok, _, data = admin_service.toggle_user_active(member.id, actor_id=admin1.id)
        assert ok is True and data["is_active_account"] is False
        assert auth_service.authenticate("membro", "SenhaSegura123!")[0] is None

        ok, _, data = admin_service.toggle_user_active(member.id, actor_id=admin1.id)
        assert ok is True and data["is_active_account"] is True

        # Terminal global toggle (incluindo fallback quando setting é removido)
        ok, _, enabled = admin_service.toggle_global_terminal()
        assert ok is True and enabled is False
        assert admin_service.get_global_terminal_enabled() is False
        ok, _, enabled = admin_service.toggle_global_terminal()
        assert ok is True and enabled is True

        AppSetting.query.filter_by(key="global_terminal_enabled").delete()
        db.session.commit()
        assert admin_service.get_global_terminal_enabled() is True
        ok, _, enabled = admin_service.toggle_global_terminal()
        assert ok is True and enabled is False

        # Toggle featured space: público permitido, privado bloqueado
        ok, _, featured = admin_service.toggle_featured_space(priv_space.id)
        assert ok is False and featured is False
        ok, _, featured = admin_service.toggle_featured_space(pub_space.id)
        assert ok is True and featured is True
        ok, _, featured = admin_service.toggle_featured_space(pub_space.id)
        assert ok is True and featured is False
