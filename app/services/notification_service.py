"""Serviço de notificações internas e deteção de menções (@username) no Elos."""

from __future__ import annotations

import logging
from typing import List, Optional

from sqlalchemy.exc import SQLAlchemyError

from app import db
from app.models import Notification, User
from app.utils.sanitizer import contains_xss_payload, extract_mentions, sanitize_plain_text

logger = logging.getLogger(__name__)


class NotificationService:
    """Gere criação, listagem, contagem e leitura de notificações in-app."""

    @staticmethod
    def _sanitize_link(link_url: Optional[str]) -> Optional[str]:
        """Normaliza caminhos internos ou URLs seguros para links de notificação."""
        if not link_url:
            return None
        cleaned = str(link_url).strip()[:255]
        if not cleaned or contains_xss_payload(cleaned):
            return None
        if cleaned.startswith("/") or cleaned.startswith(("http://", "https://")):
            return cleaned
        return None

    def create_notification(
        self,
        recipient_id: int,
        actor_id: Optional[int],
        notif_type: str,
        title: str,
        message: str,
        link_url: Optional[str] = None,
        reference_id: Optional[int] = None,
    ) -> Optional[Notification]:
        """Cria uma notificação para o destinatário ignorando auto-notificações."""
        if recipient_id is None:
            return None
        if actor_id is not None and recipient_id == actor_id:
            return None

        clean_type = sanitize_plain_text(notif_type, max_length=30) or "info"
        clean_title = sanitize_plain_text(title, max_length=160)
        clean_message = sanitize_plain_text(message, max_length=320)
        clean_link = self._sanitize_link(link_url)

        if not clean_title or not clean_message:
            return None

        try:
            notification = Notification(
                recipient_id=recipient_id,
                actor_id=actor_id,
                notif_type=clean_type,
                title=clean_title,
                message=clean_message,
                link_url=clean_link,
                reference_id=reference_id,
            )
            db.session.add(notification)
            db.session.commit()
            return notification
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("Erro ao criar notificação para utilizador %s: %s", recipient_id, exc)
            return None

    def notify_mentions(
        self,
        text: Optional[str],
        actor: User,
        link_url: Optional[str],
        context_label: str,
    ) -> int:
        """Extrai menções @username num texto e notifica cada membro válido."""
        mentions = extract_mentions(text)
        if not mentions or actor is None:
            return 0

        matched_users = User.query.filter(
            User.username.in_(mentions),
            User.is_active_account.is_(True),
        ).all()
        if not matched_users:
            return 0

        clean_context = sanitize_plain_text(context_label, max_length=120) or "uma publicação"
        created_count = 0
        for mentioned_user in matched_users:
            if mentioned_user.id == actor.id:
                continue
            notif = self.create_notification(
                recipient_id=mentioned_user.id,
                actor_id=actor.id,
                notif_type="mention",
                title=f"{actor.name} mencionou você",
                message=f"@{actor.username} mencionou você em {clean_context}.",
                link_url=link_url,
            )
            if notif is not None:
                created_count += 1
        return created_count

    def list_for_user(
        self,
        user_id: int,
        *,
        unread_only: bool = False,
        limit: int = 30,
    ) -> List[Notification]:
        """Lista notificações mais recentes de um utilizador."""
        safe_limit = max(1, min(int(limit or 30), 100))
        query = Notification.query.filter_by(recipient_id=user_id)
        if unread_only:
            query = query.filter_by(is_read=False)
        return (
            query.order_by(Notification.created_at.desc(), Notification.id.desc())
            .limit(safe_limit)
            .all()
        )

    def count_unread(self, user_id: int) -> int:
        """Conta quantas notificações não lidas um utilizador possui."""
        return Notification.query.filter_by(recipient_id=user_id, is_read=False).count()

    def mark_as_read(self, user_id: int, notification_id: Optional[int] = None) -> int:
        """Marca uma notificação específica ou todas as não lidas como lidas."""
        try:
            if notification_id is not None:
                notif = Notification.query.filter_by(
                    id=notification_id,
                    recipient_id=user_id,
                ).first()
                if not notif or notif.is_read:
                    return 0
                notif.is_read = True
                db.session.commit()
                return 1

            updated = Notification.query.filter_by(
                recipient_id=user_id,
                is_read=False,
            ).update({"is_read": True}, synchronize_session=False)
            db.session.commit()
            return int(updated or 0)
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("Erro ao marcar notificações como lidas para %s: %s", user_id, exc)
            return 0


notification_service = NotificationService()
