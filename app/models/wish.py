"""Modelos de Felicitações (Recados), Reações e Respostas no Mural."""

from __future__ import annotations

from typing import Any, Dict, Optional

from app import db
from app.models.base import TimeStampedModel

WISH_REACTION_TYPES = ("heart", "party", "rocket", "fire", "code")


class WishReaction(TimeStampedModel):
    """Reação de um utilizador (ou visitante por IP) a uma felicitação."""

    __tablename__ = "wish_reactions"

    id = db.Column(db.Integer, primary_key=True)
    wish_id = db.Column(db.Integer, db.ForeignKey("wishes.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    ip_address = db.Column(db.String(45), nullable=True)
    reaction_type = db.Column(db.String(20), default="heart", nullable=False)

    wish = db.relationship("Wish", back_populates="reactions")


class WishReply(TimeStampedModel):
    """Resposta/agradecimento numa felicitação do mural."""

    __tablename__ = "wish_replies"

    id = db.Column(db.Integer, primary_key=True)
    wish_id = db.Column(db.Integer, db.ForeignKey("wishes.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    content = db.Column(db.Text, nullable=False)

    wish = db.relationship("Wish", back_populates="replies")
    author = db.relationship("User")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "wish_id": self.wish_id,
            "user_id": self.user_id,
            "author_name": self.author.name if self.author else "Dev",
            "author_username": self.author.username if self.author else "",
            "author_avatar": self.author.profile_image if self.author else None,
            "author_initials": self.author.initials if self.author else "EL",
            "content": self.content,
            "created_at": self.created_at.strftime("%d/%m/%Y %H:%M") if self.created_at else "",
        }


class Wish(TimeStampedModel):
    """Felicitação / recado num Espaço de Celebração."""

    __tablename__ = "wishes"

    id = db.Column(db.Integer, primary_key=True)
    space_id = db.Column(
        db.Integer,
        db.ForeignKey("celebration_spaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    author = db.Column(db.String(100), nullable=False)
    role = db.Column(db.String(100), nullable=True)
    message = db.Column(db.Text, nullable=False)
    code_snippet = db.Column(db.Text, nullable=True)
    likes = db.Column(db.Integer, default=0, nullable=False)
    is_pinned = db.Column(db.Boolean, default=False, nullable=False)

    space = db.relationship("CelebrationSpace", back_populates="wishes")
    user = db.relationship("User", back_populates="wishes")
    reactions = db.relationship(
        "WishReaction",
        back_populates="wish",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )
    replies = db.relationship(
        "WishReply",
        back_populates="wish",
        lazy="dynamic",
        cascade="all, delete-orphan",
        order_by="WishReply.created_at.asc()",
    )

    def to_dict(
        self,
        current_user_id: Optional[int] = None,
        client_ip: Optional[str] = None,
        user_reaction_map: Optional[Dict[int, str]] = None,
        include_replies: bool = True,
    ) -> Dict[str, Any]:
        my_reaction: Optional[str] = None
        if user_reaction_map is not None:
            my_reaction = user_reaction_map.get(self.id)
        else:
            if current_user_id:
                rec = WishReaction.query.filter_by(wish_id=self.id, user_id=current_user_id).first()
                my_reaction = rec.reaction_type if rec else None
            elif client_ip:
                rec = WishReaction.query.filter_by(wish_id=self.id, ip_address=client_ip, user_id=None).first()
                my_reaction = rec.reaction_type if rec else None

        reaction_counts: Dict[str, int] = {}
        for reaction in self.reactions.all():
            reaction_counts[reaction.reaction_type] = reaction_counts.get(reaction.reaction_type, 0) + 1

        replies_list = [r.to_dict() for r in self.replies.all()] if include_replies else []

        return {
            "id": self.id,
            "space_id": self.space_id,
            "user_id": self.user_id,
            "author": self.author,
            "author_username": self.user.username if self.user else None,
            "author_avatar": self.user.profile_image if self.user else None,
            "author_initials": self.user.initials if self.user else (self.author[:2].upper() if self.author else "EL"),
            "role": self.role or "Comunidade Dev",
            "message": self.message,
            "code_snippet": self.code_snippet or "",
            "timestamp": self.created_at.strftime("%d/%m/%Y %H:%M") if self.created_at else "",
            "likes": self.likes,
            "is_liked": my_reaction is not None,
            "my_reaction": my_reaction,
            "reaction_counts": reaction_counts,
            "is_pinned": self.is_pinned,
            "replies": replies_list,
            "replies_count": len(replies_list),
        }

    def __repr__(self) -> str:
        return f"<Wish {self.id} by {self.author} in space {self.space_id}>"
