"""Serviço da comunidade técnica Dev (Publicações, Feed, Reações, Favoritos, Comentários e Tags)."""

from __future__ import annotations

import logging
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import and_, or_
from sqlalchemy.exc import SQLAlchemyError

from app import db
from app.models import (
    POST_REACTION_TYPES,
    POST_TYPES,
    POST_VISIBILITY_CHOICES,
    DevPost,
    PostBookmark,
    PostComment,
    PostReaction,
    User,
)
from app.services.celebration_service import celebration_service
from app.services.follow_service import follow_service
from app.services.notification_service import notification_service
from app.utils.pagination import paginate_query
from app.utils.sanitizer import parse_tags, sanitize_multiline_text, sanitize_plain_text

logger = logging.getLogger(__name__)


class CommunityService:
    """Gere partilhas técnicas, feed filtrado por privacidade, reações, favoritos e comentários."""

    @staticmethod
    def _is_authenticated(user: Optional[User]) -> bool:
        return (
            user is not None
            and bool(getattr(user, "is_authenticated", False))
            and getattr(user, "id", None) is not None
        )

    def can_view_post(self, post: Optional[DevPost], viewer: Optional[User]) -> bool:
        """Verifica se o observador pode visualizar a publicação respeitando privacidade."""
        if post is None:
            return False

        if post.visibility == "public":
            return True

        if not self._is_authenticated(viewer):
            return False
        assert viewer is not None

        if viewer.id == post.user_id or viewer.is_admin:
            return True

        if post.visibility == "followers":
            return follow_service.is_following(viewer.id, post.user_id)

        return False

    def create_post(
        self,
        user: Optional[User],
        data: Dict[str, Any],
    ) -> Tuple[Optional[DevPost], Optional[str]]:
        """Cria uma nova publicação técnica na comunidade com sanitização e menções."""
        if not self._is_authenticated(user):
            return None, "Faça login para publicar na comunidade."
        assert user is not None

        title = sanitize_plain_text(data.get("title"), max_length=200)
        if len(title) < 3:
            return None, "O título da publicação deve ter pelo menos 3 caracteres."

        body = sanitize_multiline_text(data.get("body"), max_length=5000)
        if len(body) < 3:
            return None, "O conteúdo da publicação deve ter pelo menos 3 caracteres."

        post_type = str(data.get("post_type") or "milestone").strip().lower()
        if post_type not in POST_TYPES:
            return None, "Tipo de publicação inválido."

        visibility = str(data.get("visibility") or "public").strip().lower()
        if visibility not in POST_VISIBILITY_CHOICES:
            return None, "Visibilidade da publicação inválida."

        # Mantém bloco de código sem alterar sintaxe (escapado na renderização)
        raw_code = data.get("code_snippet")
        code_snippet = (
            str(raw_code).strip()[:4000]
            if raw_code is not None and str(raw_code).strip()
            else None
        )
        code_language = sanitize_plain_text(data.get("code_language"), max_length=30).lower() or None

        tags_list = parse_tags(data.get("tags"))
        tags_str = ",".join(tags_list)[:255] if tags_list else None

        space_id: Optional[int] = None
        raw_slug = str(data.get("celebration_space_slug") or "").strip().lower()
        if raw_slug:
            space = celebration_service.get_by_slug(raw_slug)
            if not space or not celebration_service.can_view_space(space, user):
                return None, "Espaço de celebração associado não encontrado ou inacessível."
            space_id = space.id

        try:
            post = DevPost(
                user_id=user.id,
                post_type=post_type,
                title=title,
                body=body,
                code_snippet=code_snippet,
                code_language=code_language,
                tags=tags_str,
                visibility=visibility,
                celebration_space_id=space_id,
            )
            db.session.add(post)
            db.session.commit()
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("Erro ao criar publicação do utilizador %s: %s", user.id, exc)
            return None, "Erro ao criar publicação."

        notification_service.notify_mentions(
            f"{title} {body}",
            actor=user,
            link_url=f"/community#post-{post.id}",
            context_label=f"a publicação '{title}'",
        )
        return post, None

    def delete_post(self, post_id: int, actor: Optional[User]) -> Tuple[bool, str]:
        """Elimina uma publicação (apenas autor ou administrador)."""
        post = db.session.get(DevPost, post_id)
        if not post:
            return False, "Publicação não encontrada."

        if not self._is_authenticated(actor) or (actor.id != post.user_id and not actor.is_admin):
            return False, "Não tem permissão para eliminar esta publicação."

        try:
            db.session.delete(post)
            db.session.commit()
            return True, "Publicação eliminada com sucesso."
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("Erro ao eliminar publicação %s: %s", post_id, exc)
            return False, "Erro ao eliminar publicação."

    def list_feed(
        self,
        viewer: Optional[User],
        *,
        scope: str = "following",
        post_type: Optional[str] = None,
        tag: Optional[str] = None,
        search: Optional[str] = None,
        author_id: Optional[int] = None,
        bookmarked_only: bool = False,
        page: int = 1,
        per_page: int = 15,
    ) -> Dict[str, Any]:
        """Lista publicações paginadas e serializadas aplicando isolamento de privacidade e batching."""
        safe_per_page = max(1, min(int(per_page or 15), 50))
        empty_page: Dict[str, Any] = {
            "items": [],
            "page": 1,
            "per_page": safe_per_page,
            "total": 0,
            "pages": 1,
            "has_next": False,
            "has_prev": False,
        }

        viewer_id = viewer.id if self._is_authenticated(viewer) else None
        is_admin = bool(viewer.is_admin) if (viewer_id is not None and viewer is not None) else False

        query = DevPost.query

        if bookmarked_only or scope == "bookmarks":
            if viewer_id is None:
                return empty_page
            query = query.join(
                PostBookmark,
                and_(
                    PostBookmark.post_id == DevPost.id,
                    PostBookmark.user_id == viewer_id,
                ),
            )
            if not is_admin:
                following_ids = follow_service.get_following_ids(viewer_id)
                vis_conditions = [
                    DevPost.visibility == "public",
                    DevPost.user_id == viewer_id,
                ]
                if following_ids:
                    vis_conditions.append(
                        and_(
                            DevPost.visibility == "followers",
                            DevPost.user_id.in_(following_ids),
                        )
                    )
                query = query.filter(or_(*vis_conditions))
        elif author_id is not None:
            query = query.filter(DevPost.user_id == author_id)
            if viewer_id == author_id or is_admin:
                pass
            elif viewer_id is not None and follow_service.is_following(viewer_id, author_id):
                query = query.filter(DevPost.visibility.in_(["public", "followers"]))
            else:
                query = query.filter(DevPost.visibility == "public")
        elif scope == "following":
            if viewer_id is None:
                return empty_page
            following_ids = follow_service.get_following_ids(viewer_id)
            conditions = [DevPost.user_id == viewer_id]
            if following_ids:
                conditions.append(
                    and_(
                        DevPost.user_id.in_(following_ids),
                        DevPost.visibility.in_(["public", "followers"]),
                    )
                )
            query = query.filter(or_(*conditions))
        else:
            # scope == "explore" ou padrão: exclusivamente publicações públicas
            query = query.filter(DevPost.visibility == "public")

        if post_type and post_type in POST_TYPES:
            query = query.filter(DevPost.post_type == post_type)

        if tag:
            parsed_tags = parse_tags(tag, max_tags=1)
            if parsed_tags:
                target_tag = parsed_tags[0]
                query = query.filter(
                    or_(
                        DevPost.tags == target_tag,
                        DevPost.tags.like(f"{target_tag},%"),
                        DevPost.tags.like(f"%,{target_tag},%"),
                        DevPost.tags.like(f"%,{target_tag}"),
                    )
                )

        if search:
            clean_search = sanitize_plain_text(search, max_length=100)
            if clean_search:
                pattern = f"%{clean_search}%"
                query = query.filter(
                    or_(
                        DevPost.title.ilike(pattern),
                        DevPost.body.ilike(pattern),
                        DevPost.tags.ilike(pattern),
                    )
                )

        query = query.order_by(
            DevPost.is_pinned.desc(),
            DevPost.created_at.desc(),
            DevPost.id.desc(),
        )
        paginated = paginate_query(query, page=page, per_page=safe_per_page)

        posts: List[DevPost] = paginated["items"]
        post_ids = [p.id for p in posts]
        reaction_map: Dict[int, str] = {}
        bookmark_set: set[int] = set()

        if viewer_id is not None and post_ids:
            reaction_map = {
                r.post_id: r.reaction_type
                for r in PostReaction.query.filter(
                    PostReaction.post_id.in_(post_ids),
                    PostReaction.user_id == viewer_id,
                ).all()
            }
            bookmark_set = {
                b.post_id
                for b in PostBookmark.query.filter(
                    PostBookmark.post_id.in_(post_ids),
                    PostBookmark.user_id == viewer_id,
                ).all()
            }

        paginated["items"] = [
            post.to_dict(
                current_user_id=None,
                my_reaction=reaction_map.get(post.id),
                is_bookmarked=post.id in bookmark_set,
                include_comments=False,
            )
            for post in posts
        ]
        return paginated

    def toggle_reaction(
        self,
        post_id: int,
        user: Optional[User],
        reaction_type: str = "heart",
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """Adiciona, substitui ou remove a reação do utilizador numa publicação visível."""
        if not self._is_authenticated(user):
            return False, "Faça login para reagir a publicações.", {}
        assert user is not None

        clean_type = str(reaction_type or "heart").strip().lower()
        if clean_type not in POST_REACTION_TYPES:
            return (
                False,
                f"Tipo de reação inválido. Permitidos: {', '.join(POST_REACTION_TYPES)}.",
                {},
            )

        post = db.session.get(DevPost, post_id)
        if not post or not self.can_view_post(post, user):
            return False, "Publicação não encontrada ou inacessível.", {}

        existing = PostReaction.query.filter_by(
            post_id=post.id,
            user_id=user.id,
        ).first()

        try:
            is_new = False
            if existing:
                if existing.reaction_type == clean_type:
                    db.session.delete(existing)
                    reacted = False
                    my_reaction: Optional[str] = None
                    msg = "Reação removida."
                else:
                    existing.reaction_type = clean_type
                    reacted = True
                    my_reaction = clean_type
                    msg = "Reação atualizada."
            else:
                db.session.add(
                    PostReaction(
                        post_id=post.id,
                        user_id=user.id,
                        reaction_type=clean_type,
                    )
                )
                reacted = True
                my_reaction = clean_type
                is_new = True
                msg = "Reação adicionada."

            db.session.flush()
            all_reactions = PostReaction.query.filter_by(post_id=post.id).all()
            post.likes_count = len(all_reactions)
            reaction_counts: Dict[str, int] = {}
            for rec in all_reactions:
                reaction_counts[rec.reaction_type] = reaction_counts.get(rec.reaction_type, 0) + 1

            db.session.commit()
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("Erro ao alternar reação na publicação %s: %s", post_id, exc)
            return False, "Erro ao processar reação.", {}

        if is_new:
            notification_service.create_notification(
                recipient_id=post.user_id,
                actor_id=user.id,
                notif_type="post_reaction",
                title="Nova reação na sua publicação",
                message=f"{user.name} reagiu à sua publicação '{post.title}'.",
                link_url=f"/community#post-{post.id}",
                reference_id=post.id,
            )

        return (
            True,
            msg,
            {
                "reacted": reacted,
                "my_reaction": my_reaction,
                "likes_count": post.likes_count,
                "reaction_counts": reaction_counts,
            },
        )

    def toggle_bookmark(self, post_id: int, user: Optional[User]) -> Tuple[bool, str, bool]:
        """Guarda ou remove uma publicação dos favoritos do utilizador."""
        if not self._is_authenticated(user):
            return False, "Faça login para guardar publicações.", False
        assert user is not None

        post = db.session.get(DevPost, post_id)
        if not post or not self.can_view_post(post, user):
            return False, "Publicação não encontrada ou inacessível.", False

        existing = PostBookmark.query.filter_by(
            post_id=post.id,
            user_id=user.id,
        ).first()

        try:
            if existing:
                db.session.delete(existing)
                db.session.commit()
                return True, "Publicação removida dos guardados.", False

            db.session.add(PostBookmark(post_id=post.id, user_id=user.id))
            db.session.commit()
            return True, "Publicação guardada nos favoritos.", True
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("Erro ao alternar bookmark na publicação %s: %s", post_id, exc)
            return False, "Erro ao atualizar favoritos.", False

    def add_comment(
        self,
        post_id: int,
        user: Optional[User],
        content: str,
    ) -> Tuple[Optional[PostComment], Optional[str]]:
        """Publica um comentário numa publicação visível, atualiza contador e notifica envolvidos."""
        if not self._is_authenticated(user):
            return None, "Faça login para comentar publicações."
        assert user is not None

        post = db.session.get(DevPost, post_id)
        if not post or not self.can_view_post(post, user):
            return None, "Publicação não encontrada ou inacessível."

        clean_content = sanitize_multiline_text(content, max_length=1500)
        if not clean_content:
            return None, "O comentário não pode estar vazio."

        try:
            comment = PostComment(
                post_id=post.id,
                user_id=user.id,
                content=clean_content,
            )
            db.session.add(comment)
            db.session.flush()
            post.comments_count = PostComment.query.filter_by(post_id=post.id).count()
            db.session.commit()
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("Erro ao comentar na publicação %s: %s", post_id, exc)
            return None, "Erro ao publicar comentário."

        post_link = f"/community#post-{post.id}"
        notification_service.create_notification(
            recipient_id=post.user_id,
            actor_id=user.id,
            notif_type="post_comment",
            title="Novo comentário na sua publicação",
            message=f"{user.name} comentou na sua publicação '{post.title}'.",
            link_url=post_link,
            reference_id=comment.id,
        )
        notification_service.notify_mentions(
            clean_content,
            actor=user,
            link_url=post_link,
            context_label=f"um comentário em '{post.title}'",
        )
        return comment, None

    def delete_comment(
        self,
        comment_id: int,
        actor: Optional[User],
    ) -> Tuple[bool, str]:
        """Elimina um comentário (autor do comentário, autor da publicação ou admin)."""
        comment = db.session.get(PostComment, comment_id)
        if not comment:
            return False, "Comentário não encontrado."

        if not self._is_authenticated(actor) or (
            actor.id != comment.user_id
            and actor.id != comment.post.user_id
            and not actor.is_admin
        ):
            return False, "Não tem permissão para remover este comentário."

        try:
            post = comment.post
            db.session.delete(comment)
            db.session.flush()
            post.comments_count = PostComment.query.filter_by(post_id=post.id).count()
            db.session.commit()
            return True, "Comentário removido com sucesso."
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("Erro ao remover comentário %s: %s", comment_id, exc)
            return False, "Erro ao remover comentário."

    def get_trending_tags(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Agrega as tags mais populares em publicações públicas."""
        safe_limit = max(1, min(int(limit or 10), 50))
        rows = (
            db.session.query(DevPost.tags)
            .filter(DevPost.visibility == "public", DevPost.tags.isnot(None))
            .all()
        )
        counter: Counter[str] = Counter()
        for (raw_tags,) in rows:
            if not raw_tags:
                continue
            for item in str(raw_tags).split(","):
                tag = item.strip().lower()
                if tag:
                    counter[tag] += 1

        ranked = sorted(counter.items(), key=lambda pair: (-pair[1], pair[0]))[:safe_limit]
        return [{"tag": tag, "count": count} for tag, count in ranked]


community_service = CommunityService()
