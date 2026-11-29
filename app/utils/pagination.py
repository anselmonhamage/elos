"""Helper de paginação reutilizável para consultas SQLAlchemy."""

from __future__ import annotations

import math
from typing import Any, Dict


def paginate_query(query: Any, page: int = 1, per_page: int = 20, max_per_page: int = 50) -> Dict[str, Any]:
    """Pagina uma query SQLAlchemy retornando metadados padronizados."""
    safe_page = max(1, int(page or 1))
    safe_per_page = max(1, min(int(per_page or 20), max_per_page))
    total = query.count()
    pages = max(1, math.ceil(total / safe_per_page)) if total else 1
    if safe_page > pages:
        safe_page = pages

    items = query.offset((safe_page - 1) * safe_per_page).limit(safe_per_page).all()
    return {
        "items": items,
        "page": safe_page,
        "per_page": safe_per_page,
        "total": total,
        "pages": pages,
        "has_next": safe_page < pages,
        "has_prev": safe_page > 1,
    }
