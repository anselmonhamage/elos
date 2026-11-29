"""Helpers seguros para parsing de variáveis de ambiente."""

from __future__ import annotations

from typing import Any, Mapping, Optional


def parse_bool(value: Any, default: bool = False) -> bool:
    """Converte strings e booleanos de variáveis de ambiente para bool."""
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    if isinstance(value, str):
        return value.strip().lower() in ("true", "1", "yes", "on")
    return default


def parse_int(value: Any, default: int = 0) -> int:
    """Converte valores de variáveis de ambiente para inteiro com fallback seguro."""
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    if value is None:
        return default
    try:
        return int(value)
    except (ValueError, TypeError):
        return default


def get_env_or_raise(env_dict: Mapping[str, str], key: str, error_msg: Optional[str] = None) -> str:
    """Obtém uma variável de ambiente obrigatória ou lança ValueError."""
    value = env_dict.get(key)
    if value is None or value == "":
        raise ValueError(error_msg or f"Environment variable {key} is required but not set")
    return value
