"""Serviço de grafo social (seguir, pedidos em contas privadas e relacionamentos)."""

from __future__ import annotations

import logging
from typing import Dict, List, Optional, Tuple

from sqlalchemy.exc import SQLAlchemyError

from app import db
from app.models import Follow, User
from app.services.notification_service import notification_service

logger = logging.getLogger(__name__)


class FollowService:
    """Gere conexões de seguimento entre membros, aprovações e contadores sociais."""

    def follow_user(
        self,
        follower: User,
        target: User,
    ) -> Tuple[bool, str, Optional[str]]:
        """Cria uma relação de seguimento (aceite imediatamente ou pendente em conta privada)."""
        if follower.id == target.id:
            return False, "Você não pode seguir a si mesmo.", None

        if not target.is_active_account:
            return False, "Não é possível seguir uma conta inativa.", None

        existing = Follow.query.filter_by(
            follower_id=follower.id,
            followed_id=target.id,
        ).first()
        if existing:
            if existing.status == "pending":
                return True, f"Pedido de seguimento já enviado para @{target.username}.", "pending"
            return True, f"Você já segue @{target.username}.", "accepted"

        status = "pending" if target.is_private_account else "accepted"
        try:
            link = Follow(
                follower_id=follower.id,
                followed_id=target.id,
                status=status,
            )
            db.session.add(link)
            db.session.commit()
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("Erro ao seguir utilizador %s -> %s: %s", follower.id, target.id, exc)
            return False, "Erro ao processar o seguimento.", None

        if status == "pending":
            notification_service.create_notification(
                recipient_id=target.id,
                actor_id=follower.id,
                notif_type="follow_request",
                title="Novo pedido de seguimento",
                message=f"{follower.name} (@{follower.username}) pediu para seguir você.",
                link_url="/network",
                reference_id=link.id,
            )
            return True, f"Pedido de seguimento enviado para @{target.username}.", "pending"

        notification_service.create_notification(
            recipient_id=target.id,
            actor_id=follower.id,
            notif_type="follow",
            title="Novo seguidor",
            message=f"{follower.name} (@{follower.username}) começou a seguir você.",
            link_url=f"/u/{follower.username}",
            reference_id=link.id,
        )
        return True, f"Agora você segue @{target.username}.", "accepted"

    def unfollow_user(self, follower_id: int, target_id: int) -> Tuple[bool, str]:
        """Remove uma relação de seguimento ou cancela um pedido pendente."""
        link = Follow.query.filter_by(
            follower_id=follower_id,
            followed_id=target_id,
        ).first()
        if not link:
            return False, "Você não segue este utilizador."

        try:
            db.session.delete(link)
            db.session.commit()
            return True, "Deixou de seguir este utilizador."
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("Erro ao deixar de seguir %s -> %s: %s", follower_id, target_id, exc)
            return False, "Erro ao remover seguimento."

    def respond_to_request(
        self,
        target_user_id: int,
        follow_id: int,
        accept: bool,
    ) -> Tuple[bool, str]:
        """Aceita ou recusa um pedido de seguimento pendente dirigido ao utilizador."""
        link = db.session.get(Follow, follow_id)
        if not link or link.followed_id != target_user_id or link.status != "pending":
            return False, "Pedido de seguimento não encontrado ou já processado."

        try:
            if accept:
                link.status = "accepted"
                db.session.commit()

                target_user = db.session.get(User, target_user_id)
                if target_user:
                    notification_service.create_notification(
                        recipient_id=link.follower_id,
                        actor_id=target_user.id,
                        notif_type="follow_accepted",
                        title="Pedido de seguimento aceite",
                        message=f"{target_user.name} (@{target_user.username}) aceitou o seu pedido de seguimento.",
                        link_url=f"/u/{target_user.username}",
                        reference_id=link.id,
                    )
                return True, "Pedido de seguimento aceite."

            db.session.delete(link)
            db.session.commit()
            return True, "Pedido de seguimento recusado."
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("Erro ao responder pedido de seguimento %s: %s", follow_id, exc)
            return False, "Erro ao processar o pedido de seguimento."

    def is_following(self, follower_id: Optional[int], target_id: int) -> bool:
        """Verifica se follower_id segue target_id com estado 'accepted'."""
        if not follower_id or follower_id == target_id:
            return False
        return (
            Follow.query.filter_by(
                follower_id=follower_id,
                followed_id=target_id,
                status="accepted",
            ).first()
            is not None
        )

    def get_relationship_status(self, viewer_id: Optional[int], target_id: int) -> str:
        """Retorna o estado da relação do observador face ao utilizador alvo."""
        if not viewer_id:
            return "none"
        if viewer_id == target_id:
            return "self"

        link = Follow.query.filter_by(
            follower_id=viewer_id,
            followed_id=target_id,
        ).first()
        if not link:
            return "none"
        if link.status == "accepted":
            return "following"
        if link.status == "pending":
            return "pending"
        return "none"

    def get_following_ids(self, user_id: int) -> List[int]:
        """Retorna os IDs dos utilizadores seguidos com aprovação."""
        rows = (
            db.session.query(Follow.followed_id)
            .filter_by(follower_id=user_id, status="accepted")
            .all()
        )
        return [row[0] for row in rows]

    def get_follower_ids(self, user_id: int) -> List[int]:
        """Retorna os IDs dos seguidores aprovados de um utilizador."""
        rows = (
            db.session.query(Follow.follower_id)
            .filter_by(followed_id=user_id, status="accepted")
            .all()
        )
        return [row[0] for row in rows]

    def list_followers(self, user_id: int) -> List[User]:
        """Lista os seguidores aprovados e ativos de um utilizador."""
        return (
            User.query.join(Follow, Follow.follower_id == User.id)
            .filter(
                Follow.followed_id == user_id,
                Follow.status == "accepted",
                User.is_active_account.is_(True),
            )
            .order_by(Follow.created_at.desc(), User.id.desc())
            .all()
        )

    def list_following(self, user_id: int) -> List[User]:
        """Lista os utilizadores ativos que user_id segue com aprovação."""
        return (
            User.query.join(Follow, Follow.followed_id == User.id)
            .filter(
                Follow.follower_id == user_id,
                Follow.status == "accepted",
                User.is_active_account.is_(True),
            )
            .order_by(Follow.created_at.desc(), User.id.desc())
            .all()
        )

    def list_pending_requests(self, user_id: int) -> List[Follow]:
        """Lista pedidos de seguimento pendentes recebidos por user_id."""
        return (
            Follow.query.filter_by(followed_id=user_id, status="pending")
            .order_by(Follow.created_at.desc(), Follow.id.desc())
            .all()
        )

    def get_counts(self, user_id: int) -> Dict[str, int]:
        """Retorna contadores de seguidores, seguindo e pedidos pendentes."""
        return {
            "followers": Follow.query.filter_by(followed_id=user_id, status="accepted").count(),
            "following": Follow.query.filter_by(follower_id=user_id, status="accepted").count(),
            "pending_requests": Follow.query.filter_by(followed_id=user_id, status="pending").count(),
        }


follow_service = FollowService()
