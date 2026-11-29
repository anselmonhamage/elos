"""Modelo de utilizador com perfil técnico/dev e controlo de privacidade."""

from __future__ import annotations

from typing import Any, Dict, List

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app import db
from app.models.base import TimeStampedModel


class User(UserMixin, TimeStampedModel):
    """Conta de membro dev/tech na comunidade Elos."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(40), unique=True, nullable=False, index=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(512), nullable=False)

    # Perfil profissional de tecnologia
    headline = db.Column(db.String(140), nullable=True)
    bio = db.Column(db.Text, nullable=True)
    tech_stack = db.Column(db.String(300), nullable=True)
    location = db.Column(db.String(100), nullable=True)
    github_url = db.Column(db.String(255), nullable=True)
    linkedin_url = db.Column(db.String(255), nullable=True)
    website_url = db.Column(db.String(255), nullable=True)
    birthday_month = db.Column(db.Integer, nullable=True)
    birthday_day = db.Column(db.Integer, nullable=True)

    # Preferências, avatar local e privacidade
    profile_image = db.Column(db.String(512), nullable=True)
    is_private_account = db.Column(db.Boolean, default=False, nullable=False)
    active_step = db.Column(db.Integer, default=1, nullable=False)
    is_active_account = db.Column(db.Boolean, default=True, nullable=False)

    # Relacionamentos
    roles = db.relationship("Role", secondary="user_roles", back_populates="users", lazy="joined")
    celebration_spaces = db.relationship(
        "CelebrationSpace",
        back_populates="owner",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )
    wishes = db.relationship("Wish", back_populates="user", lazy="dynamic")
    posts = db.relationship(
        "DevPost",
        back_populates="author",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )
    notifications = db.relationship(
        "Notification",
        foreign_keys="Notification.recipient_id",
        back_populates="recipient",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )

    @property
    def is_active(self) -> bool:
        return bool(self.is_active_account)

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def has_role(self, slug: str) -> bool:
        return any(r.slug == slug for r in self.roles)

    @property
    def is_admin(self) -> bool:
        return self.has_role("admin")

    @property
    def is_writer(self) -> bool:
        return self.has_role("writer") or self.has_role("admin")

    @property
    def tech_stack_list(self) -> List[str]:
        if not self.tech_stack:
            return []
        return [item.strip() for item in self.tech_stack.split(",") if item.strip()]

    @property
    def initials(self) -> str:
        parts = [p for p in (self.name or "").strip().split() if p]
        if len(parts) >= 2:
            return f"{parts[0][0]}{parts[-1][0]}".upper()
        return (self.name or "EL")[:2].upper()

    def to_dict(self, include_email: bool = False) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "id": self.id,
            "username": self.username,
            "name": self.name,
            "initials": self.initials,
            "headline": self.headline or "Profissional de Tecnologia",
            "bio": self.bio or "",
            "tech_stack": self.tech_stack_list,
            "location": self.location or "",
            "github_url": self.github_url,
            "linkedin_url": self.linkedin_url,
            "website_url": self.website_url,
            "birthday_month": self.birthday_month,
            "birthday_day": self.birthday_day,
            "profile_image": self.profile_image,
            "is_private_account": self.is_private_account,
            "is_admin": self.is_admin,
            "is_writer": self.is_writer,
            "roles": [r.slug for r in self.roles],
            "created_at": self.created_at.strftime("%d/%m/%Y") if self.created_at else "",
        }
        if include_email:
            payload["email"] = self.email
        return payload

    def __repr__(self) -> str:
        return f"<User @{self.username}>"
