"""Modelo de notificações internas em tempo real no Elos."""

from __future__ import annotations

from typing import Any, Dict

from app import db
from app.models.base import TimeStampedModel


class Notification(TimeStampedModel):
    """Notificação in-app (seguimentos, pedidos, felicitações, comentários, menções)."""

    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    recipient_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    actor_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    notif_type = db.Column(db.String(30), nullable=False, index=True)
    title = db.Column(db.String(160), nullable=False)
    message = db.Column(db.String(320), nullable=False)
    link_url = db.Column(db.String(255), nullable=True)
    reference_id = db.Column(db.Integer, nullable=True)
    is_read = db.Column(db.Boolean, default=False, nullable=False, index=True)

    recipient = db.relationship("User", foreign_keys=[recipient_id], back_populates="notifications")
    actor = db.relationship("User", foreign_keys=[actor_id])

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "notif_type": self.notif_type,
            "title": self.title,
            "message": self.message,
            "link_url": self.link_url or "/",
            "reference_id": self.reference_id,
            "is_read": self.is_read,
            "actor_name": self.actor.name if self.actor else "Elos",
            "actor_username": self.actor.username if self.actor else "",
            "actor_avatar": self.actor.profile_image if self.actor else None,
            "actor_initials": self.actor.initials if self.actor else "EL",
            "created_at": self.created_at.strftime("%d/%m/%Y %H:%M") if self.created_at else "",
        }

    def __repr__(self) -> str:
        return f"<Notification {self.id} ({self.notif_type}) -> user {self.recipient_id}>"
