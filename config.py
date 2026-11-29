"""Configuração centralizada da aplicação Elos (Self-Hosted).

Suporta desenvolvimento local com SQLite e produção self-hosted com PostgreSQL
controlado por variáveis de ambiente no ficheiro `.env`.
"""

from __future__ import annotations

import importlib.util
import os
from datetime import timedelta

from dotenv import load_dotenv

load_dotenv()


def _parse_bool(value: str | bool | None, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    return str(value).strip().lower() in ("true", "1", "yes", "on")


def _parse_int(value: str | int | None, default: int) -> int:
    if isinstance(value, int):
        return value
    if value is None:
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _normalize_database_url(url: str) -> str:
    normalized = url.replace("postgres://", "postgresql://", 1) if url.startswith("postgres://") else url
    if normalized.startswith("postgresql://"):
        if importlib.util.find_spec("psycopg") is None and importlib.util.find_spec("psycopg2") is not None:
            normalized = normalized.replace("postgresql://", "postgresql+psycopg2://", 1)
    return normalized


IS_PRODUCTION = _parse_bool(os.environ.get("IS_PRODUCTION"), default=False)
DATABASE_URL = os.environ.get("DATABASE_URL")

if IS_PRODUCTION and DATABASE_URL:
    SQLALCHEMY_DATABASE_URI = _normalize_database_url(DATABASE_URL)
else:
    SQLALCHEMY_DATABASE_URI = "sqlite:///elos.db"

SQLALCHEMY_TRACK_MODIFICATIONS = False

SECRET_KEY = os.environ.get("SECRET_KEY", "elos-dev-secret-change-in-production")

WTF_CSRF_ENABLED = True
WTF_CSRF_TIME_LIMIT = 3600
WTF_CSRF_HEADERS = ["X-CSRFToken", "X-CSRF-Token"]

REMEMBER_COOKIE_DURATION = timedelta(days=30)
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = _parse_bool(
    os.environ.get("SESSION_COOKIE_SECURE"),
    default=IS_PRODUCTION,
)

DEBUG = _parse_bool(os.environ.get("FLASK_DEBUG"), default=not IS_PRODUCTION)

MAX_CONTENT_LENGTH = _parse_int(os.environ.get("MAX_CONTENT_LENGTH"), 16 * 1024 * 1024)
MAX_IMAGE_SIZE_MB = _parse_int(os.environ.get("MAX_IMAGE_SIZE_MB"), 10)
ALLOWED_IMAGE_EXTENSIONS = {
    ext.strip().lower()
    for ext in os.environ.get("ALLOWED_IMAGE_EXTENSIONS", "jpg,jpeg,png,webp,gif").split(",")
    if ext.strip()
}

CORS_ORIGINS = [
    origin.strip()
    for origin in os.environ.get(
        "CORS_ORIGINS",
        "http://localhost:5000,http://127.0.0.1:5000,http://localhost:8000,http://127.0.0.1:8000",
    ).split(",")
    if origin.strip()
]
