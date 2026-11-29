"""Mixin base de modelos persistentes com timestamps UTC e soft-delete."""

from __future__ import annotations

from datetime import datetime, timezone

from app import db


def utcnow() -> datetime:
    """Retorna datetime UTC naive consistente entre SQLite e PostgreSQL."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class TimeStampedModel(db.Model):
    """Classe abstrata com `created_at`, `updated_at` e `deleted_at`."""

    __abstract__ = True

    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=True)
    deleted_at = db.Column(db.DateTime, nullable=True)
