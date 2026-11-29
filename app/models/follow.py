"""Modelo de grafo social (seguir / pedidos de seguimento)."""

from __future__ import annotations

from typing import Any, Dict

from app import db
from app.models.base import TimeStampedModel


class Follow(TimeStampedModel):
    """Relação direcional de seguimento entre dois utilizadores."""

    __tablename__ = "follows"
    __table_args__ = (
        db.UniqueConstraint("follower_id", "followed_id", name="uq_follows_follower_followed"),
    )

    id = db.Column(db.Integer, primary_key=True)
    follower_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    followed_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    status = db.Column(db.String(20), default="accepted", nullable=False, index=True)  # accepted | pending

    follower = db.relationship("User", foreign_keys=[follower_id], backref=db.backref("following_links", lazy="dynamic", cascade="all, delete-orphan"))
    followed = db.relationship("User", foreign_keys=[followed_id], backref=db.backref("follower_links", lazy="dynamic", cascade="all, delete-orphan"))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "follower_id": self.follower_id,
            "followed_id": self.followed_id,
            "status": self.status,
            "created_at": self.created_at.strftime("%d/%m/%Y %H:%M") if self.created_at else "",
        }

    def __repr__(self) -> str:
        return f"<Follow {self.follower_id}->{self.followed_id} ({self.status})>"
