"""Modelos de partilha técnica e comunicação da comunidade Dev (Posts, Reações, Comentários, Guardados)."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from app import db
from app.models.base import TimeStampedModel

POST_TYPES = ("kudos", "milestone", "snippet", "discussion", "release")
POST_VISIBILITY_CHOICES = ("public", "followers")
POST_REACTION_TYPES = ("heart", "rocket", "fire", "bulb", "clap")


class DevPost(TimeStampedModel):
    """Publicação da comunidade de devs/tech (kudos, conquistas, snippets, discussões, releases)."""

    __tablename__ = "dev_posts"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    post_type = db.Column(db.String(20), default="milestone", nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    body = db.Column(db.Text, nullable=False)
    code_snippet = db.Column(db.Text, nullable=True)
    code_language = db.Column(db.String(30), nullable=True)
    tags = db.Column(db.String(255), nullable=True)
    visibility = db.Column(db.String(20), default="public", nullable=False, index=True)
    celebration_space_id = db.Column(
        db.Integer,
        db.ForeignKey("celebration_spaces.id", ondelete="SET NULL"),
        nullable=True,
    )
    likes_count = db.Column(db.Integer, default=0, nullable=False)
    comments_count = db.Column(db.Integer, default=0, nullable=False)
    is_pinned = db.Column(db.Boolean, default=False, nullable=False)

    author = db.relationship("User", back_populates="posts")
    celebration_space = db.relationship("CelebrationSpace")
    reactions = db.relationship(
        "PostReaction",
        back_populates="post",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )
    comments = db.relationship(
        "PostComment",
        back_populates="post",
        lazy="dynamic",
        cascade="all, delete-orphan",
        order_by="PostComment.created_at.asc()",
    )
    bookmarks = db.relationship(
        "PostBookmark",
        back_populates="post",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )

    @property
    def tags_list(self) -> List[str]:
        if not self.tags:
            return []
        return [t.strip() for t in self.tags.split(",") if t.strip()]

    def to_dict(
        self,
        current_user_id: Optional[int] = None,
        my_reaction: Optional[str] = None,
        is_bookmarked: Optional[bool] = None,
        include_comments: bool = False,
    ) -> Dict[str, Any]:
        if my_reaction is None and current_user_id:
            rec = PostReaction.query.filter_by(post_id=self.id, user_id=current_user_id).first()
            my_reaction = rec.reaction_type if rec else None

        if is_bookmarked is None and current_user_id:
            is_bookmarked = PostBookmark.query.filter_by(post_id=self.id, user_id=current_user_id).first() is not None

        reaction_counts: Dict[str, int] = {}
        for reaction in self.reactions.all():
            reaction_counts[reaction.reaction_type] = reaction_counts.get(reaction.reaction_type, 0) + 1

        payload: Dict[str, Any] = {
            "id": self.id,
            "user_id": self.user_id,
            "author_name": self.author.name if self.author else "Dev",
            "author_username": self.author.username if self.author else "",
            "author_headline": (self.author.headline or "Profissional de Tecnologia") if self.author else "",
            "author_avatar": self.author.profile_image if self.author else None,
            "author_initials": self.author.initials if self.author else "EL",
            "post_type": self.post_type,
            "title": self.title,
            "body": self.body,
            "code_snippet": self.code_snippet or "",
            "code_language": self.code_language or "",
            "tags": self.tags_list,
            "visibility": self.visibility,
            "celebration_space_slug": self.celebration_space.slug if self.celebration_space else None,
            "celebration_space_title": self.celebration_space.title if self.celebration_space else None,
            "likes_count": self.likes_count,
            "comments_count": self.comments_count,
            "is_pinned": self.is_pinned,
            "my_reaction": my_reaction,
            "reaction_counts": reaction_counts,
            "is_bookmarked": bool(is_bookmarked),
            "created_at": self.created_at.strftime("%d/%m/%Y %H:%M") if self.created_at else "",
        }
        if include_comments:
            payload["comments"] = [c.to_dict() for c in self.comments.all()]
        return payload

    def __repr__(self) -> str:
        return f"<DevPost {self.id} ({self.post_type})>"


class PostReaction(TimeStampedModel):
    """Reação única por utilizador numa publicação da comunidade."""

    __tablename__ = "post_reactions"
    __table_args__ = (
        db.UniqueConstraint("post_id", "user_id", name="uq_post_reactions_post_user"),
    )

    id = db.Column(db.Integer, primary_key=True)
    post_id = db.Column(db.Integer, db.ForeignKey("dev_posts.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    reaction_type = db.Column(db.String(20), default="heart", nullable=False)

    post = db.relationship("DevPost", back_populates="reactions")


class PostComment(TimeStampedModel):
    """Comentário numa publicação técnica da comunidade."""

    __tablename__ = "post_comments"

    id = db.Column(db.Integer, primary_key=True)
    post_id = db.Column(db.Integer, db.ForeignKey("dev_posts.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    content = db.Column(db.Text, nullable=False)

    post = db.relationship("DevPost", back_populates="comments")
    author = db.relationship("User")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "post_id": self.post_id,
            "user_id": self.user_id,
            "author_name": self.author.name if self.author else "Dev",
            "author_username": self.author.username if self.author else "",
            "author_avatar": self.author.profile_image if self.author else None,
            "author_initials": self.author.initials if self.author else "EL",
            "content": self.content,
            "created_at": self.created_at.strftime("%d/%m/%Y %H:%M") if self.created_at else "",
        }


class PostBookmark(TimeStampedModel):
    """Publicação guardada/favoritada por um utilizador."""

    __tablename__ = "post_bookmarks"
    __table_args__ = (
        db.UniqueConstraint("post_id", "user_id", name="uq_post_bookmarks_post_user"),
    )

    id = db.Column(db.Integer, primary_key=True)
    post_id = db.Column(db.Integer, db.ForeignKey("dev_posts.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)

    post = db.relationship("DevPost", back_populates="bookmarks")
