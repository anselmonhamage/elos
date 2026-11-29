"""Serviço de armazenamento local 100% self-hosted com validação de imagens."""

from __future__ import annotations

import logging
import os
import uuid
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional

from flask import current_app
from PIL import Image, UnidentifiedImageError

logger = logging.getLogger(__name__)


class StorageError(ValueError):
    """Erro de validação ou persistência de ficheiro no storage local."""


class BaseStorageBackend(ABC):
    """Interface abstrata para backends de armazenamento (extensível sem vendor lock-in)."""

    @abstractmethod
    def save_image(
        self,
        file_storage,
        *,
        subdir: str = "",
        unique_prefix: str = "",
        max_size_mb: Optional[int] = None,
    ) -> str:
        """Valida e guarda uma imagem retornando o caminho web acessível."""

    @abstractmethod
    def delete_file(self, file_url_or_path: str) -> bool:
        """Remove um ficheiro previamente guardado."""


class LocalStorageService(BaseStorageBackend):
    """Backend de armazenamento em disco local para implantações self-hosted."""

    def _get_upload_root(self) -> Path:
        root = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
        root.mkdir(parents=True, exist_ok=True)
        return root

    def _allowed_extensions(self) -> set[str]:
        configured = current_app.config.get("ALLOWED_IMAGE_EXTENSIONS")
        if configured:
            return {ext.lower().lstrip(".") for ext in configured}
        return {"jpg", "jpeg", "png", "webp", "gif"}

    def save_image(
        self,
        file_storage,
        *,
        subdir: str = "",
        unique_prefix: str = "",
        max_size_mb: Optional[int] = None,
    ) -> str:
        if not file_storage or not getattr(file_storage, "filename", ""):
            raise StorageError("Nenhum ficheiro de imagem foi enviado.")

        original_name = str(file_storage.filename)
        ext = os.path.splitext(original_name)[1].lower().lstrip(".")
        allowed = self._allowed_extensions()
        if ext not in allowed:
            raise StorageError(
                f"Formato '.{ext or 'desconhecido'}' não permitido. Use: {', '.join(sorted(allowed)).upper()}."
            )

        limit_mb = max_size_mb if max_size_mb is not None else int(current_app.config.get("MAX_IMAGE_SIZE_MB", 10))
        max_bytes = limit_mb * 1024 * 1024

        stream = file_storage.stream
        stream.seek(0, os.SEEK_END)
        file_size = stream.tell()
        stream.seek(0)

        if file_size == 0:
            raise StorageError("O ficheiro enviado está vazio.")
        if file_size > max_bytes:
            size_mb = round(file_size / (1024 * 1024), 2)
            raise StorageError(
                f"A imagem '{original_name}' tem {size_mb}MB. O limite máximo é {limit_mb}MB."
            )

        # Valida cabeçalho real da imagem com Pillow (bloqueia scripts disfarçados)
        try:
            with Image.open(stream) as img:
                img.verify()
        except (UnidentifiedImageError, OSError) as exc:
            raise StorageError(f"O ficheiro '{original_name}' não é uma imagem válida.") from exc
        finally:
            stream.seek(0)

        upload_root = self._get_upload_root()
        safe_subdir = Path(subdir.strip("/\\")) if subdir else Path("")
        if ".." in safe_subdir.parts:
            raise StorageError("Subdiretório de upload inválido.")

        target_dir = (upload_root / safe_subdir).resolve()
        if upload_root != target_dir and upload_root not in target_dir.parents:
            raise StorageError("Caminho de destino fora da pasta de uploads.")
        target_dir.mkdir(parents=True, exist_ok=True)

        safe_prefix = "".join(c for c in unique_prefix if c.isalnum() or c in ("_", "-"))
        unique_name = f"{safe_prefix}{uuid.uuid4().hex[:12]}.{ext}"
        target_path = target_dir / unique_name
        file_storage.save(str(target_path))

        rel_path = target_path.relative_to(upload_root).as_posix()
        return f"/static/uploads/{rel_path}"

    def delete_file(self, file_url_or_path: str) -> bool:
        if not file_url_or_path:
            return False

        raw = str(file_url_or_path).strip()
        prefix = "/static/uploads/"
        if raw.startswith(prefix):
            rel = raw[len(prefix) :]
        elif raw.startswith("static/uploads/"):
            rel = raw[len("static/uploads/") :]
        elif not raw.startswith(("http://", "https://", "/")):
            rel = raw
        else:
            return False

        upload_root = self._get_upload_root()
        candidate = (upload_root / rel).resolve()
        if upload_root not in candidate.parents:
            logger.warning("Tentativa de remoção fora da pasta de uploads ignorada: %s", raw)
            return False

        if candidate.is_file():
            try:
                candidate.unlink()
                return True
            except OSError as exc:
                logger.warning("Falha ao remover ficheiro local %s: %s", candidate, exc)
                return False
        return False


storage_service = LocalStorageService()
