"""Sanitização de texto, proteção contra XSS e normalização de identificadores no Elos."""

from __future__ import annotations

import html
import re
import unicodedata
from typing import List, Optional
from urllib.parse import urlparse

_MAX_UNESCAPE_PASSES = 3
_CONTROL_AND_ZW_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u200b-\u200f\ufeff]")
_SCHEME_GAP = r"[\t\r\n\x00-\x1f\u200b-\u200f\ufeff]*"


def _obfuscated_literal_pattern(word: str) -> str:
    return _SCHEME_GAP.join(re.escape(ch) for ch in word)


_DANGEROUS_SCHEME_RE = re.compile(
    rf"(?:{_obfuscated_literal_pattern('javascript')}|"
    rf"{_obfuscated_literal_pattern('vbscript')})\s*:|"
    rf"{_obfuscated_literal_pattern('data')}\s*:\s*"
    rf"{_obfuscated_literal_pattern('text')}\s*/\s*{_obfuscated_literal_pattern('html')}",
    re.IGNORECASE,
)

_EVENT_HANDLER_RE = re.compile(r"\bon[a-z]{2,30}\s*=", re.IGNORECASE)
_ANGLE_OR_TAG_RE = re.compile(r"[<>]")
_DANGEROUS_BLOCK_RE = re.compile(
    r"<\s*(script|style|iframe|object|embed)\b[^>]*>.*?<\s*/\s*\1\s*>",
    re.IGNORECASE | re.DOTALL,
)
_UNCLOSED_DANGEROUS_BLOCK_RE = re.compile(
    r"<\s*(?:script|style|iframe|object|embed)\b.*$",
    re.IGNORECASE | re.DOTALL,
)
_INNER_HTML_TAG_RE = re.compile(r"<[^<>]*>")
_UNCLOSED_TAG_START_RE = re.compile(r"<\s*/?\s*[a-zA-Z!?][^>]*")
_INLINE_WHITESPACE_RE = re.compile(r"\s+")
_MENTION_RE = re.compile(r"(?<![a-zA-Z0-9_])@([a-zA-Z0-9_][a-zA-Z0-9_.-]{1,31})")


def _decode_entities_iteratively(text: str) -> str:
    current = unicodedata.normalize("NFKC", text)
    for _ in range(_MAX_UNESCAPE_PASSES):
        unescaped = html.unescape(current)
        if unescaped == current:
            break
        current = unicodedata.normalize("NFKC", unescaped)
    return current


def contains_xss_payload(value: Optional[str]) -> bool:
    """Deteta tags HTML, event handlers inline ou esquemas URI perigosos."""
    if not value:
        return False

    raw = _CONTROL_AND_ZW_RE.sub("", str(value))
    decoded = _CONTROL_AND_ZW_RE.sub("", _decode_entities_iteratively(raw))

    for candidate in (raw, decoded):
        if _ANGLE_OR_TAG_RE.search(candidate):
            return True
        if _DANGEROUS_SCHEME_RE.search(candidate):
            return True
        if _EVENT_HANDLER_RE.search(candidate):
            return True
    return False


def sanitize_plain_text(
    value: Optional[str],
    *,
    max_length: Optional[int] = None,
    collapse_whitespace: bool = True,
) -> str:
    """Remove HTML/XSS mantendo apenas texto limpo."""
    if value is None:
        return ""

    text = _CONTROL_AND_ZW_RE.sub("", str(value))
    text = _decode_entities_iteratively(text)

    for _ in range(5):
        previous = text
        text = _DANGEROUS_BLOCK_RE.sub("", text)
        text = _INNER_HTML_TAG_RE.sub("", text)
        if text == previous:
            break

    text = _UNCLOSED_DANGEROUS_BLOCK_RE.sub("", text)
    text = _UNCLOSED_TAG_START_RE.sub("", text)
    text = text.replace("<", "").replace(">", "")
    text = _DANGEROUS_SCHEME_RE.sub("", text)
    text = _EVENT_HANDLER_RE.sub("", text)

    if collapse_whitespace:
        text = _INLINE_WHITESPACE_RE.sub(" ", text).strip()
    else:
        text = text.strip()

    if max_length is not None and max_length > 0:
        text = text[:max_length].strip()

    return text


def sanitize_multiline_text(value: Optional[str], *, max_length: Optional[int] = None) -> str:
    """Sanitiza textos multilinha preservando parágrafos (quebras de linha)."""
    if value is None:
        return ""

    normalized = str(value).replace("\r\n", "\n").replace("\r", "\n")
    lines = [
        sanitize_plain_text(line, collapse_whitespace=False)
        for line in normalized.split("\n")
    ]
    cleaned = "\n".join(lines).strip()
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)

    if max_length is not None and max_length > 0:
        cleaned = cleaned[:max_length].strip()
    return cleaned


def slugify(value: str, max_length: int = 80) -> str:
    """Converte texto livre para slug amigável de URL."""
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = text.encode("ascii", "ignore").decode("ascii").lower()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    text = re.sub(r"-{2,}", "-", text)
    if max_length > 0:
        text = text[:max_length].strip("-")
    return text or "elos"


def normalize_username(value: str) -> str:
    """Normaliza um @username para minúsculas alfanuméricas com `_` ou `-`."""
    raw = unicodedata.normalize("NFKD", str(value or ""))
    raw = raw.encode("ascii", "ignore").decode("ascii").lower().lstrip("@")
    cleaned = re.sub(r"[^a-z0-9_-]+", "", raw)
    cleaned = cleaned.strip("_-")[:32]
    return cleaned


def parse_tags(raw: Optional[str], max_tags: int = 8) -> List[str]:
    """Normaliza lista de tags separadas por vírgula ou espaço."""
    if not raw:
        return []
    parts = re.split(r"[,;\s]+", str(raw))
    seen: set[str] = set()
    tags: List[str] = []
    for part in parts:
        cleaned = part.strip().lstrip("#").lower()
        cleaned = re.sub(r"[^a-z0-9_+.#-]", "", cleaned)[:28]
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            tags.append(cleaned)
            if len(tags) >= max_tags:
                break
    return tags


def extract_mentions(text: Optional[str]) -> List[str]:
    """Extrai nomes de utilizador mencionados com @username em ordem única."""
    if not text:
        return []
    seen: set[str] = set()
    mentions: List[str] = []
    for match in _MENTION_RE.findall(str(text)):
        uname = match.lower().rstrip(".")
        if uname and uname not in seen:
            seen.add(uname)
            mentions.append(uname)
    return mentions


def sanitize_url(url: Optional[str], max_length: int = 255) -> Optional[str]:
    """Valida e limpa URLs externos permitindo apenas http:// ou https://."""
    if not url:
        return None
    cleaned = str(url).strip()[:max_length]
    if not cleaned:
        return None
    if not cleaned.startswith(("http://", "https://")):
        cleaned = f"https://{cleaned}"
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return None
    if contains_xss_payload(cleaned):
        return None
    return cleaned
