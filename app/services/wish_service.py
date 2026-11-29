"""Serviço de Felicitações (Recados), Reações, Fixação e Respostas no Mural."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.exc import SQLAlchemyError

from app import db
from app.models import (
    WISH_REACTION_TYPES,
    CelebrationSpace,
    User,
    Wish,
    WishReaction,
    WishReply,
)
from app.services.celebration_service import celebration_service
from app.services.notification_service import notification_service
from app.utils.sanitizer import sanitize_multiline_text, sanitize_plain_text

logger = logging.getLogger(__name__)


class WishService:
    """Gere o mural de felicitações, reações múltiplas, pin e respostas por espaço."""

    @staticmethod
    def _is_authenticated(user: Optional[User]) -> bool:
        return (
            user is not None
            and bool(getattr(user, "is_authenticated", False))
            and getattr(user, "id", None) is not None
        )

    def list_wishes_for_space(
        self,
        space_id: int,
        *,
        current_user_id: Optional[int] = None,
        client_ip: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Lista felicitações (fixadas primeiro, depois mais recentes) sem consultas N+1 de reações."""
        wishes = (
            Wish.query.filter_by(space_id=space_id)
            .order_by(Wish.is_pinned.desc(), Wish.created_at.desc(), Wish.id.desc())
            .all()
        )
        if not wishes:
            return []

        wish_ids = [w.id for w in wishes]
        user_reaction_map: Dict[int, str] = {}
        if current_user_id is not None:
            reactions = WishReaction.query.filter(
                WishReaction.wish_id.in_(wish_ids),
                WishReaction.user_id == current_user_id,
            ).all()
            user_reaction_map = {r.wish_id: r.reaction_type for r in reactions}
        elif client_ip:
            reactions = WishReaction.query.filter(
                WishReaction.wish_id.in_(wish_ids),
                WishReaction.user_id.is_(None),
                WishReaction.ip_address == client_ip,
            ).all()
            user_reaction_map = {r.wish_id: r.reaction_type for r in reactions}

        return [
            wish.to_dict(
                current_user_id=current_user_id,
                client_ip=client_ip,
                user_reaction_map=user_reaction_map,
                include_replies=True,
            )
            for wish in wishes
        ]

    def create_wish(
        self,
        space: CelebrationSpace,
        user: Optional[User],
        *,
        author: Optional[str] = None,
        role: Optional[str] = None,
        message: str,
        code_snippet: Optional[str] = None,
        invite_token: Optional[str] = None,
    ) -> Tuple[Optional[Wish], Optional[str]]:
        """Publica uma nova felicitação validando permissões do espaço e sanitizando texto."""
        allowed, err = celebration_service.can_wish_in_space(
            space,
            user,
            invite_token=invite_token,
        )
        if not allowed:
            return None, err

        clean_message = sanitize_multiline_text(message, max_length=2000)
        if len(clean_message) < 2:
            return None, "A mensagem de felicitação deve ter pelo menos 2 caracteres."

        raw_author = author if (author and str(author).strip()) else (user.name if user else "")
        clean_author = sanitize_plain_text(raw_author, max_length=100)
        if not clean_author:
            return None, "Informe o nome do autor da felicitação."

        raw_role = (
            role
            if (role and str(role).strip())
            else (user.headline if (user and user.headline) else "Comunidade Dev")
        )
        clean_role = sanitize_plain_text(raw_role, max_length=100) or "Comunidade Dev"

        # Preserva code_snippet bruto (escapado com segurança na renderização)
        raw_code = (
            str(code_snippet).strip()[:1000]
            if code_snippet is not None and str(code_snippet).strip()
            else None
        )

        try:
            wish = Wish(
                space_id=space.id,
                user_id=user.id if user else None,
                author=clean_author,
                role=clean_role,
                message=clean_message,
                code_snippet=raw_code,
            )
            db.session.add(wish)
            db.session.commit()
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("Erro ao criar felicitação no espaço %s: %s", space.id, exc)
            return None, "Erro ao guardar felicitação."

        space_link = f"/s/{space.slug}"
        notification_service.create_notification(
            recipient_id=space.owner_id,
            actor_id=user.id if user else None,
            notif_type="wish",
            title="Nova felicitação no seu espaço!",
            message=f"{clean_author} deixou uma felicitação em '{space.title}'.",
            link_url=space_link,
            reference_id=wish.id,
        )
        if user is not None:
            notification_service.notify_mentions(
                clean_message,
                actor=user,
                link_url=space_link,
                context_label=f"uma felicitação em '{space.title}'",
            )

        return wish, None

    def react_to_wish(
        self,
        wish_id: int,
        *,
        reaction_type: str = "heart",
        user_id: Optional[int] = None,
        client_ip: Optional[str] = None,
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """Alterna, substitui ou adiciona uma reação a uma felicitação recalculando totais."""
        clean_type = str(reaction_type or "heart").strip().lower()
        if clean_type not in WISH_REACTION_TYPES:
            return (
                False,
                f"Tipo de reação inválido. Opções permitidas: {', '.join(WISH_REACTION_TYPES)}.",
                {},
            )

        if user_id is None and not client_ip:
            return False, "Não foi possível identificar o autor da reação.", {}

        wish = db.session.get(Wish, wish_id)
        if not wish:
            return False, "Felicitação não encontrada.", {}

        if user_id is not None:
            existing = WishReaction.query.filter_by(
                wish_id=wish.id,
                user_id=user_id,
            ).first()
        else:
            existing = WishReaction.query.filter_by(
                wish_id=wish.id,
                user_id=None,
                ip_address=client_ip,
            ).first()

        try:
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
                    WishReaction(
                        wish_id=wish.id,
                        user_id=user_id,
                        ip_address=None if user_id is not None else client_ip,
                        reaction_type=clean_type,
                    )
                )
                reacted = True
                my_reaction = clean_type
                msg = "Reação adicionada."

            db.session.flush()
            all_reactions = WishReaction.query.filter_by(wish_id=wish.id).all()
            wish.likes = len(all_reactions)

            reaction_counts: Dict[str, int] = {}
            for rec in all_reactions:
                reaction_counts[rec.reaction_type] = reaction_counts.get(rec.reaction_type, 0) + 1

            db.session.commit()
            return (
                True,
                msg,
                {
                    "reacted": reacted,
                    "my_reaction": my_reaction,
                    "likes": wish.likes,
                    "reaction_counts": reaction_counts,
                },
            )
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("Erro ao reagir à felicitação %s: %s", wish_id, exc)
            return False, "Erro ao processar reação.", {}

    def toggle_pin_wish(
        self,
        wish_id: int,
        actor: Optional[User],
    ) -> Tuple[bool, str, bool]:
        """Fixa ou desafixa uma felicitação no topo (apenas anfitrião do espaço ou admin)."""
        wish = db.session.get(Wish, wish_id)
        if not wish:
            return False, "Felicitação não encontrada.", False

        if not self._is_authenticated(actor) or (
            actor.id != wish.space.owner_id and not actor.is_admin
        ):
            return (
                False,
                "Apenas o anfitrião do espaço ou um administrador pode fixar felicitações.",
                wish.is_pinned,
            )

        try:
            wish.is_pinned = not wish.is_pinned
            db.session.commit()
            msg = "Felicitação fixada no topo." if wish.is_pinned else "Felicitação desafixada."
            return True, msg, wish.is_pinned
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("Erro ao alternar pin na felicitação %s: %s", wish_id, exc)
            return False, "Erro ao atualizar estado de fixação.", wish.is_pinned

    def delete_wish(
        self,
        wish_id: int,
        actor: Optional[User],
    ) -> Tuple[bool, str]:
        """Remove uma felicitação (autor da felicitação, dono do espaço ou admin)."""
        wish = db.session.get(Wish, wish_id)
        if not wish:
            return False, "Felicitação não encontrada."

        if not self._is_authenticated(actor) or (
            actor.id != wish.user_id
            and actor.id != wish.space.owner_id
            and not actor.is_admin
        ):
            return False, "Não tem permissão para remover esta felicitação."

        try:
            db.session.delete(wish)
            db.session.commit()
            return True, "Felicitação removida com sucesso."
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("Erro ao remover felicitação %s: %s", wish_id, exc)
            return False, "Erro ao remover felicitação."

    def add_reply(
        self,
        wish_id: int,
        user: Optional[User],
        content: str,
        invite_token: Optional[str] = None,
    ) -> Tuple[Optional[WishReply], Optional[str]]:
        """Adiciona uma resposta a uma felicitação validando acesso ao espaço e notificando envolvidos."""
        if not self._is_authenticated(user):
            return None, "Faça login para responder a uma felicitação."
        assert user is not None

        wish = db.session.get(Wish, wish_id)
        if not wish:
            return None, "Felicitação não encontrada."

        if not celebration_service.can_view_space(wish.space, user, invite_token=invite_token):
            return None, "Não tem permissão para aceder a este espaço."

        clean_content = sanitize_multiline_text(content, max_length=1500)
        if not clean_content:
            return None, "A resposta não pode estar vazia."

        try:
            reply = WishReply(
                wish_id=wish.id,
                user_id=user.id,
                content=clean_content,
            )
            db.session.add(reply)
            db.session.commit()
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("Erro ao adicionar resposta à felicitação %s: %s", wish_id, exc)
            return None, "Erro ao enviar resposta."

        space_link = f"/s/{wish.space.slug}"
        notified_ids: set[int] = set()
        if wish.user_id and wish.user_id != user.id:
            notification_service.create_notification(
                recipient_id=wish.user_id,
                actor_id=user.id,
                notif_type="wish_reply",
                title="Nova resposta à sua felicitação",
                message=f"{user.name} respondeu à sua felicitação em '{wish.space.title}'.",
                link_url=space_link,
                reference_id=reply.id,
            )
            notified_ids.add(wish.user_id)

        if wish.space.owner_id != user.id and wish.space.owner_id not in notified_ids:
            notification_service.create_notification(
                recipient_id=wish.space.owner_id,
                actor_id=user.id,
                notif_type="wish_reply",
                title="Nova resposta no mural de felicitações",
                message=f"{user.name} respondeu a uma felicitação em '{wish.space.title}'.",
                link_url=space_link,
                reference_id=reply.id,
            )

        notification_service.notify_mentions(
            clean_content,
            actor=user,
            link_url=space_link,
            context_label=f"uma resposta em '{wish.space.title}'",
        )

        return reply, None


wish_service = WishService()
