"""Utilitários partilhados do Elos."""

from app.utils.env_parser import get_env_or_raise, parse_bool, parse_int
from app.utils.i18n import (
    DEFAULT_LANGUAGE,
    LANG_COOKIE_NAME,
    LANGUAGE_META,
    SUPPORTED_LANGUAGES,
    get_js_translations,
    normalize_language,
    resolve_language,
    translate,
)
from app.utils.pagination import paginate_query
from app.utils.sanitizer import (
    contains_xss_payload,
    extract_mentions,
    normalize_username,
    parse_tags,
    sanitize_multiline_text,
    sanitize_plain_text,
    sanitize_url,
    slugify,
)

__all__ = [
    "DEFAULT_LANGUAGE",
    "LANG_COOKIE_NAME",
    "LANGUAGE_META",
    "SUPPORTED_LANGUAGES",
    "get_js_translations",
    "normalize_language",
    "resolve_language",
    "translate",
    "parse_bool",
    "parse_int",
    "get_env_or_raise",
    "paginate_query",
    "contains_xss_payload",
    "sanitize_plain_text",
    "sanitize_multiline_text",
    "slugify",
    "normalize_username",
    "parse_tags",
    "extract_mentions",
    "sanitize_url",
]
