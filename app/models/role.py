"""Modelos de papéis (RBAC) e associação utilizador-papel."""

from __future__ import annotations

from app import db
from app.models.base import TimeStampedModel


class Role(db.Model):
    """Papel de permissão na plataforma (admin, writer, user)."""

    __tablename__ = "roles"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    slug = db.Column(db.String(50), unique=True, nullable=False, index=True)

    users = db.relationship("User", secondary="user_roles", back_populates="roles")

    def to_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "slug": self.slug}

    def __repr__(self) -> str:
        return f"<Role {self.slug}>"


class UserRole(TimeStampedModel):
    """Tabela associativa entre utilizadores e papéis RBAC."""

    __tablename__ = "user_roles"

    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    role_id = db.Column(db.Integer, db.ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True)
