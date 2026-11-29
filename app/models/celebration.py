"""Modelos de Espaços de Celebração (sessões multi-utilizador), Terminal e Configurações."""

from __future__ import annotations

import json
import secrets
from typing import Any, Dict, List

from app import db
from app.models.base import TimeStampedModel

OCCASION_TYPES = ("birthday", "promotion", "launch", "milestone", "tribute")
VISIBILITY_CHOICES = ("public", "followers", "private")
WHO_CAN_WISH_CHOICES = ("authenticated", "followers", "writers_only")


def _generate_invite_token() -> str:
    return secrets.token_urlsafe(16)


class CelebrationSpace(TimeStampedModel):
    """Espaço interativo de celebração e felicitações com 4 passos por utilizador."""

    __tablename__ = "celebration_spaces"

    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    slug = db.Column(db.String(100), unique=True, nullable=False, index=True)

    title = db.Column(db.String(180), nullable=False)
    subtitle = db.Column(db.String(280), nullable=True)
    occasion_type = db.Column(db.String(30), default="birthday", nullable=False, index=True)
    event_date = db.Column(db.Date, nullable=True)

    # Controlo de visibilidade e quem pode deixar felicitações
    visibility = db.Column(db.String(20), default="public", nullable=False, index=True)
    who_can_wish = db.Column(db.String(20), default="authenticated", nullable=False)
    invite_token = db.Column(db.String(40), unique=True, nullable=False, default=_generate_invite_token)

    # Passo 1: Boas-vindas & Galeria
    welcome_title = db.Column(db.String(200), nullable=False)
    welcome_content = db.Column(db.Text, nullable=False)
    image_filename = db.Column(db.String(512), nullable=True)
    image_filenames = db.Column(db.Text, nullable=True)  # JSON list de URLs/nomes locais
    image_fit = db.Column(db.String(20), default="contain", nullable=False)

    # Passo 2: Mensagem Especial
    special_title = db.Column(db.String(200), nullable=False)
    special_content = db.Column(db.Text, nullable=False)

    # Passo 3: Terminal Interativo
    terminal_enabled = db.Column(db.Boolean, default=True, nullable=False)

    # Destaque e arquivo
    is_featured = db.Column(db.Boolean, default=False, nullable=False, index=True)
    is_archived = db.Column(db.Boolean, default=False, nullable=False)

    # Relacionamentos
    owner = db.relationship("User", back_populates="celebration_spaces")
    wishes = db.relationship(
        "Wish",
        back_populates="space",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )
    terminal_commands = db.relationship(
        "TerminalCommand",
        back_populates="space",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )

    def get_images_list(self) -> List[str]:
        if self.image_filenames:
            try:
                parsed = json.loads(self.image_filenames)
                if isinstance(parsed, list):
                    return [str(item) for item in parsed if item]
            except (ValueError, TypeError):
                pass
        if self.image_filename:
            return [self.image_filename]
        return []

    def set_images_list(self, images: List[str]) -> None:
        cleaned = [img for img in images if img]
        self.image_filenames = json.dumps(cleaned)
        self.image_filename = cleaned[0] if cleaned else ""

    def to_dict(self, include_invite: bool = False) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "id": self.id,
            "owner_id": self.owner_id,
            "owner_username": self.owner.username if self.owner else "",
            "owner_name": self.owner.name if self.owner else "",
            "owner_avatar": self.owner.profile_image if self.owner else None,
            "owner_initials": self.owner.initials if self.owner else "EL",
            "slug": self.slug,
            "title": self.title,
            "subtitle": self.subtitle or "",
            "occasion_type": self.occasion_type,
            "event_date": self.event_date.isoformat() if self.event_date else None,
            "visibility": self.visibility,
            "who_can_wish": self.who_can_wish,
            "welcome_title": self.welcome_title,
            "welcome_content": self.welcome_content,
            "images": self.get_images_list(),
            "image_fit": self.image_fit or "contain",
            "special_title": self.special_title,
            "special_content": self.special_content,
            "terminal_enabled": self.terminal_enabled,
            "is_featured": self.is_featured,
            "is_archived": self.is_archived,
            "wishes_count": self.wishes.count(),
            "created_at": self.created_at.strftime("%d/%m/%Y") if self.created_at else "",
        }
        if include_invite:
            payload["invite_token"] = self.invite_token
        return payload

    def __repr__(self) -> str:
        return f"<CelebrationSpace {self.slug} ({self.visibility})>"


class TerminalCommand(TimeStampedModel):
    """Comandos customizados do terminal interativo por espaço de celebração."""

    __tablename__ = "terminal_commands"
    __table_args__ = (
        db.UniqueConstraint("space_id", "command", name="uq_terminal_commands_space_command"),
    )

    id = db.Column(db.Integer, primary_key=True)
    space_id = db.Column(
        db.Integer,
        db.ForeignKey("celebration_spaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    command = db.Column(db.String(60), nullable=False)
    response = db.Column(db.Text, nullable=False)

    space = db.relationship("CelebrationSpace", back_populates="terminal_commands")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "space_id": self.space_id,
            "command": self.command,
            "response": self.response,
        }

    def __repr__(self) -> str:
        return f"<TerminalCommand {self.command} (space={self.space_id})>"


class AppSetting(TimeStampedModel):
    """Configurações globais da instância self-hosted."""

    __tablename__ = "app_settings"

    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(80), unique=True, nullable=False, index=True)
    value = db.Column(db.Text, nullable=False)

    def __repr__(self) -> str:
        return f"<AppSetting {self.key}={self.value}>"
