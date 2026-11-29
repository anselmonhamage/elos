"""Testes unitários de sanitização, paginação, parsing de ambiente e storage local."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pytest
from werkzeug.datastructures import FileStorage

from app.models import User
from app.services.storage_service import StorageError, storage_service
from app.utils.env_parser import get_env_or_raise, parse_bool, parse_int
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


class TestSanitizer:
    """Valida proteção contra XSS e normalização de strings."""

    @pytest.mark.parametrize(
        "payload",
        [
            "<script>alert(1)</script>",
            "&lt;script&gt;alert(1)&lt;/script&gt;",
            "<img src=x onerror=alert(1)>",
            "onclick=steal()",
            "javascript:alert(1)",
            "java\tscript:alert(1)",
            "data:text/html,<svg/onload=alert(1)>",
        ],
    )
    def test_contains_xss_payload_detects_dangerous_inputs(self, payload: str) -> None:
        assert contains_xss_payload(payload) is True

    def test_contains_xss_payload_allows_clean_text(self) -> None:
        assert contains_xss_payload("Feliz aniversário dev! Deploy 100% estável.") is False
        assert contains_xss_payload("") is False
        assert contains_xss_payload(None) is False

    def test_sanitize_plain_text_strips_html_and_truncates(self) -> None:
        dirty = "  <b>Olá</b> <script>evil()</script>   Mundo  "
        assert sanitize_plain_text(dirty) == "Olá Mundo"
        assert sanitize_plain_text("abcdef", max_length=4) == "abcd"
        assert sanitize_plain_text(None) == ""
        assert sanitize_plain_text("a   b", collapse_whitespace=False) == "a   b"

    def test_sanitize_multiline_text_preserves_paragraphs_and_cleans_xss(self) -> None:
        raw = "Linha 1 <script>bad()</script>\r\n\r\n\r\n\r\nLinha 2 <i>ok</i>"
        cleaned = sanitize_multiline_text(raw)
        assert cleaned == "Linha 1\n\nLinha 2 ok"
        assert sanitize_multiline_text(None) == ""

    def test_slugify_handles_accents_symbols_and_empty(self) -> None:
        assert slugify("Aniversário da Cláudia — v2.0!") == "aniversario-da-claudia-v2-0"
        assert slugify("!!!@@@") == "elos"
        assert slugify("titulo muito longo de celebracao", max_length=12) == "titulo-muito"

    def test_normalize_username_cleans_and_limits(self) -> None:
        assert normalize_username("@João.Silva_Dev!") == "joaosilva_dev"
        assert normalize_username("---ana-dev---") == "ana-dev"
        assert len(normalize_username("a" * 50)) == 32

    def test_parse_tags_deduplicates_and_caps(self) -> None:
        tags = parse_tags("#Python, flask; Docker  python  C++ #Next.js", max_tags=4)
        assert tags == ["python", "flask", "docker", "c++"]
        assert parse_tags(None) == []

    def test_extract_mentions_ignores_emails_and_deduplicates(self) -> None:
        text = "Parabéns @Ana_Dev e @bruno.tech! Repita @ana_dev, e-mail teste@elos.dev."
        assert extract_mentions(text) == ["ana_dev", "bruno.tech"]
        assert extract_mentions("") == []

    def test_sanitize_url_accepts_safe_and_rejects_malicious(self) -> None:
        assert sanitize_url("https://github.com/elos-dev") == "https://github.com/elos-dev"
        assert sanitize_url("github.com/elos-dev") == "https://github.com/elos-dev"
        assert sanitize_url("javascript:alert(1)") is None
        assert sanitize_url("https://evil.test/<script>") is None
        assert sanitize_url("") is None
        assert sanitize_url(None) is None


class TestEnvParserAndPagination:
    """Valida helpers de variáveis de ambiente e paginação SQLAlchemy."""

    def test_parse_bool_variants(self) -> None:
        assert parse_bool(True) is True
        assert parse_bool(False) is False
        assert parse_bool(None, default=True) is True
        assert parse_bool("yes") is True
        assert parse_bool("1") is True
        assert parse_bool("ON") is True
        assert parse_bool("false") is False
        assert parse_bool(123, default=True) is True

    def test_parse_int_variants(self) -> None:
        assert parse_int(42) == 42
        assert parse_int("15") == 15
        assert parse_int("invalido", default=9) == 9
        assert parse_int(object(), default=7) == 7
        assert parse_int(None, default=3) == 3

    def test_get_env_or_raise(self) -> None:
        env = {"SECRET": "ok", "EMPTY": ""}
        assert get_env_or_raise(env, "SECRET") == "ok"
        with pytest.raises(ValueError, match="MISSING"):
            get_env_or_raise(env, "MISSING")
        with pytest.raises(ValueError, match="custom msg"):
            get_env_or_raise(env, "EMPTY", "custom msg")

    def test_paginate_query_edges_and_bounds(self, app, create_user) -> None:
        empty = paginate_query(User.query, page=1, per_page=5)
        assert empty["total"] == 0
        assert empty["pages"] == 1
        assert empty["has_next"] is False
        assert empty["has_prev"] is False

        for i in range(7):
            create_user(name=f"Dev {i}", email=f"dev{i}@elos.test", username=f"dev_{i}")

        p1 = paginate_query(User.query.order_by(User.id.asc()), page=1, per_page=3)
        assert len(p1["items"]) == 3
        assert p1["total"] == 7
        assert p1["pages"] == 3
        assert p1["has_next"] is True
        assert p1["has_prev"] is False

        # Página acima do limite é ajustada para a última página
        p_overflow = paginate_query(User.query.order_by(User.id.asc()), page=99, per_page=3)
        assert p_overflow["page"] == 3
        assert len(p_overflow["items"]) == 1
        assert p_overflow["has_next"] is False
        assert p_overflow["has_prev"] is True

        # max_per_page limita per_page excessivo
        p_capped = paginate_query(User.query, page=0, per_page=100, max_per_page=4)
        assert p_capped["page"] == 1
        assert p_capped["per_page"] == 4
        assert len(p_capped["items"]) == 4


class TestLocalStorageService:
    """Valida uploads locais, validação Pillow, limites e proteção contra path traversal."""

    def test_save_and_delete_valid_image(self, app, sample_image_bytes) -> None:
        fs = FileStorage(
            stream=sample_image_bytes("PNG"),
            filename="foto.png",
            content_type="image/png",
        )
        url = storage_service.save_image(fs, subdir="avatars", unique_prefix="avatar_")
        assert url.startswith("/static/uploads/avatars/avatar_")
        assert url.endswith(".png")

        upload_root = Path(app.config["UPLOAD_FOLDER"])
        rel = url.removeprefix("/static/uploads/")
        saved_file = upload_root / rel
        assert saved_file.is_file()

        assert storage_service.delete_file(url) is True
        assert not saved_file.exists()
        assert storage_service.delete_file(url) is False

    def test_rejects_missing_empty_corrupt_and_disallowed_files(self, app) -> None:
        with pytest.raises(StorageError, match="Nenhum ficheiro"):
            storage_service.save_image(None)

        empty_fs = FileStorage(stream=BytesIO(b""), filename="vazio.png")
        with pytest.raises(StorageError, match="vazio"):
            storage_service.save_image(empty_fs)

        bad_ext = FileStorage(stream=BytesIO(b"<svg></svg>"), filename="xss.svg")
        with pytest.raises(StorageError, match="não permitido"):
            storage_service.save_image(bad_ext)

        corrupt = FileStorage(stream=BytesIO(b"<script>alert(1)</script>"), filename="fake.png")
        with pytest.raises(StorageError, match="não é uma imagem válida"):
            storage_service.save_image(corrupt)

    def test_rejects_oversized_image(self, app, sample_image_bytes) -> None:
        big_payload = BytesIO(sample_image_bytes("PNG").getvalue() + (b"\x00" * (2 * 1024 * 1024)))
        fs = FileStorage(stream=big_payload, filename="grande.png")
        with pytest.raises(StorageError, match="limite máximo"):
            storage_service.save_image(fs, max_size_mb=1)

    def test_blocks_path_traversal_on_save_and_delete(self, app, tmp_path, sample_image_bytes) -> None:
        fs = FileStorage(stream=sample_image_bytes("PNG"), filename="ok.png")
        with pytest.raises(StorageError, match="Subdiretório"):
            storage_service.save_image(fs, subdir="../fora")

        outside = tmp_path / "secret.txt"
        outside.write_text("protegido", encoding="utf-8")

        assert storage_service.delete_file("../secret.txt") is False
        assert storage_service.delete_file("/static/uploads/../secret.txt") is False
        assert storage_service.delete_file("https://example.com/avatar.png") is False
        assert outside.exists()
