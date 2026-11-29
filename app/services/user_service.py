"""Serviço de perfil de utilizador, descoberta de devs e aniversários da rede."""

from __future__ import annotations

import logging
from datetime import date
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import and_, func, or_
from sqlalchemy.exc import SQLAlchemyError

from app import db
from app.models import Follow, User
from app.services.follow_service import follow_service
from app.services.storage_service import StorageError, storage_service
from app.utils.env_parser import parse_bool
from app.utils.sanitizer import (
    normalize_username,
    sanitize_multiline_text,
    sanitize_plain_text,
    sanitize_url,
)

logger = logging.getLogger(__name__)


class UserService:
    """Gere consultas de perfis, edição de conta, descoberta de devs e aniversários."""

    def get_by_id(self, user_id: int) -> Optional[User]:
        """Obtém um utilizador pelo ID primário."""
        return db.session.get(User, user_id)

    def get_by_username(self, username: str) -> Optional[User]:
        """Obtém um utilizador pelo @username normalizado."""
        clean = normalize_username(username)
        if not clean:
            return None
        return User.query.filter_by(username=clean).first()

    def get_by_email(self, email: str) -> Optional[User]:
        """Obtém um utilizador pelo endereço de e-mail em minúsculas."""
        clean = str(email or "").strip().lower()
        if not clean:
            return None
        return User.query.filter_by(email=clean).first()

    @staticmethod
    def _clean_tech_stack(raw: Any) -> Optional[str]:
        """Limpa e deduplica tags da stack tecnológica separadas por vírgula."""
        if raw is None:
            return None
        if isinstance(raw, (list, tuple)):
            parts = [str(item) for item in raw]
        else:
            parts = str(raw).replace(";", ",").split(",")

        seen: set[str] = set()
        cleaned_items: List[str] = []
        for part in parts:
            cleaned = sanitize_plain_text(part, max_length=40)
            key = cleaned.lower()
            if cleaned and key not in seen:
                seen.add(key)
                cleaned_items.append(cleaned)

        joined = ",".join(cleaned_items)[:300].rstrip(",")
        return joined or None

    @staticmethod
    def _parse_optional_int(value: Any, *, field_label: str, min_val: int, max_val: int) -> Tuple[bool, Optional[int], str]:
        """Valida inteiros opcionais dentro de um intervalo fechado."""
        if value is None or value == "":
            return True, None, ""
        if isinstance(value, bool):
            return False, None, f"Valor inválido para {field_label}."
        try:
            parsed = int(value)
        except (TypeError, ValueError):
            return False, None, f"Valor inválido para {field_label}."
        if not (min_val <= parsed <= max_val):
            return False, None, f"{field_label} deve estar entre {min_val} e {max_val}."
        return True, parsed, ""

    def update_profile(
        self,
        user: User,
        data: Dict[str, Any],
        profile_image_file: Any = None,
    ) -> Tuple[bool, str]:
        """Atualiza dados sanitizados do perfil técnico e avatar local do utilizador."""
        updates: Dict[str, Any] = {}

        if "name" in data:
            clean_name = sanitize_plain_text(data.get("name"), max_length=100)
            if len(clean_name) < 2:
                return False, "O nome deve ter pelo menos 2 caracteres."
            updates["name"] = clean_name

        if "username" in data and data.get("username") is not None and str(data.get("username")).strip():
            clean_username = normalize_username(str(data.get("username")))
            if len(clean_username) < 3:
                return False, "O username deve ter pelo menos 3 caracteres válidos."
            if clean_username != user.username:
                existing = User.query.filter_by(username=clean_username).first()
                if existing and existing.id != user.id:
                    return False, "Este @username já está em uso."
                updates["username"] = clean_username

        if "headline" in data:
            updates["headline"] = sanitize_plain_text(data.get("headline"), max_length=140) or None

        if "bio" in data:
            updates["bio"] = sanitize_multiline_text(data.get("bio"), max_length=600) or None

        if "location" in data:
            updates["location"] = sanitize_plain_text(data.get("location"), max_length=100) or None

        if "tech_stack" in data:
            updates["tech_stack"] = self._clean_tech_stack(data.get("tech_stack"))

        for url_field in ("github_url", "linkedin_url", "website_url"):
            if url_field in data:
                updates[url_field] = sanitize_url(data.get(url_field))

        candidate_day = user.birthday_day
        candidate_month = user.birthday_month
        if "birthday_day" in data:
            ok, parsed_day, err = self._parse_optional_int(
                data.get("birthday_day"),
                field_label="O dia do aniversário",
                min_val=1,
                max_val=31,
            )
            if not ok:
                return False, err
            updates["birthday_day"] = parsed_day
            candidate_day = parsed_day

        if "birthday_month" in data:
            ok, parsed_month, err = self._parse_optional_int(
                data.get("birthday_month"),
                field_label="O mês do aniversário",
                min_val=1,
                max_val=12,
            )
            if not ok:
                return False, err
            updates["birthday_month"] = parsed_month
            candidate_month = parsed_month

        if candidate_day is not None and candidate_month is not None:
            try:
                date(2024, candidate_month, candidate_day)
            except ValueError:
                return False, "Data de aniversário inválida para o mês selecionado."

        if "is_private_account" in data:
            updates["is_private_account"] = parse_bool(data.get("is_private_account"), default=False)

        old_avatar = user.profile_image
        new_avatar_url: Optional[str] = None
        if profile_image_file is not None and getattr(profile_image_file, "filename", ""):
            try:
                new_avatar_url = storage_service.save_image(
                    profile_image_file,
                    subdir="avatars",
                    unique_prefix="avatar_",
                    max_size_mb=4,
                )
            except StorageError as exc:
                return False, str(exc)
            updates["profile_image"] = new_avatar_url

        try:
            for field, val in updates.items():
                setattr(user, field, val)
            db.session.commit()
        except SQLAlchemyError as exc:
            db.session.rollback()
            if new_avatar_url:
                storage_service.delete_file(new_avatar_url)
            logger.error("Erro ao atualizar perfil do utilizador %s: %s", user.id, exc)
            return False, "Erro ao guardar alterações do perfil."

        if new_avatar_url and old_avatar and old_avatar != new_avatar_url:
            storage_service.delete_file(old_avatar)

        return True, "Perfil atualizado com sucesso."

    def delete_account(self, user: User) -> Tuple[bool, str]:
        """Elimina a conta do utilizador e limpa avatar e imagens locais associadas."""
        files_to_remove: List[str] = []
        if user.profile_image:
            files_to_remove.append(user.profile_image)
        for space in user.celebration_spaces.all():
            files_to_remove.extend(space.get_images_list())

        try:
            db.session.delete(user)
            db.session.commit()
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("Erro ao eliminar conta do utilizador %s: %s", user.id, exc)
            return False, "Erro ao eliminar a conta."

        for file_path in files_to_remove:
            storage_service.delete_file(file_path)

        return True, "Conta eliminada com sucesso."

    def search_users(
        self,
        query: str,
        *,
        limit: int = 20,
        exclude_user_id: Optional[int] = None,
    ) -> List[User]:
        """Pesquisa utilizadores ativos por nome, @username, cargo ou stack tecnológica."""
        clean = sanitize_plain_text(query, max_length=100)
        if not clean:
            return []

        safe_limit = max(1, min(int(limit or 20), 50))
        pattern = f"%{clean}%"
        q = User.query.filter(
            User.is_active_account.is_(True),
            or_(
                User.name.ilike(pattern),
                User.username.ilike(pattern),
                User.headline.ilike(pattern),
                User.tech_stack.ilike(pattern),
            ),
        )
        if exclude_user_id is not None:
            q = q.filter(User.id != exclude_user_id)

        return q.order_by(User.name.asc(), User.id.asc()).limit(safe_limit).all()

    def get_suggested_devs(
        self,
        viewer_id: Optional[int],
        *,
        limit: int = 6,
    ) -> List[Dict[str, Any]]:
        """Sugere devs ativos ainda não seguidos, ordenados por popularidade e recência."""
        safe_limit = max(1, min(int(limit or 6), 30))
        excluded_ids: set[int] = set()
        if viewer_id is not None:
            excluded_ids.add(viewer_id)
            excluded_ids.update(follow_service.get_following_ids(viewer_id))

        followers_count_col = func.count(Follow.id).label("followers_count")
        q = (
            db.session.query(User, followers_count_col)
            .outerjoin(
                Follow,
                and_(Follow.followed_id == User.id, Follow.status == "accepted"),
            )
            .filter(User.is_active_account.is_(True))
        )
        if excluded_ids:
            q = q.filter(~User.id.in_(excluded_ids))

        rows = (
            q.group_by(User.id)
            .order_by(followers_count_col.desc(), User.created_at.desc(), User.id.desc())
            .limit(safe_limit)
            .all()
        )

        suggestions: List[Dict[str, Any]] = []
        for candidate, count_val in rows:
            payload = candidate.to_dict()
            payload["followers_count"] = int(count_val or 0)
            payload["relationship_status"] = follow_service.get_relationship_status(
                viewer_id,
                candidate.id,
            )
            suggestions.append(payload)
        return suggestions

    @staticmethod
    def _next_birthday(today: date, month: int, day: int) -> date:
        """Calcula a próxima ocorrência de um aniversário lidando com ano bissexto e viragem de ano."""

        def _safe_date(year: int) -> date:
            try:
                return date(year, month, day)
            except ValueError:
                return date(year, 2, 28)

        candidate = _safe_date(today.year)
        if candidate < today:
            candidate = _safe_date(today.year + 1)
        return candidate

    def get_upcoming_birthdays(
        self,
        viewer_id: int,
        *,
        days_ahead: int = 30,
        reference_date: Optional[date] = None,
    ) -> List[Dict[str, Any]]:
        """Lista próximos aniversários da rede seguida + próprio utilizador ordenados por proximidade."""
        today = reference_date or date.today()
        safe_days = max(0, int(days_ahead))

        network_ids = set(follow_service.get_following_ids(viewer_id))
        network_ids.add(viewer_id)

        users = User.query.filter(
            User.id.in_(network_ids),
            User.is_active_account.is_(True),
            User.birthday_month.isnot(None),
            User.birthday_day.isnot(None),
        ).all()

        upcoming: List[Dict[str, Any]] = []
        for member in users:
            assert member.birthday_month is not None and member.birthday_day is not None
            next_bday = self._next_birthday(today, member.birthday_month, member.birthday_day)
            days_until = (next_bday - today).days
            if 0 <= days_until <= safe_days:
                upcoming.append(
                    {
                        "id": member.id,
                        "user_id": member.id,
                        "name": member.name,
                        "username": member.username,
                        "initials": member.initials,
                        "profile_image": member.profile_image,
                        "headline": member.headline or "Profissional de Tecnologia",
                        "birthday_day": member.birthday_day,
                        "birthday_month": member.birthday_month,
                        "next_birthday": next_bday.isoformat(),
                        "days_until": days_until,
                        "is_today": days_until == 0,
                        "is_self": member.id == viewer_id,
                    }
                )

        upcoming.sort(key=lambda item: (item["days_until"], item["name"].lower()))
        return upcoming

    def update_active_step(self, user: User, step: int) -> bool:
        """Atualiza o passo ativo (1 a 4) na jornada de celebração do utilizador."""
        if isinstance(step, bool):
            return False
        try:
            parsed = int(step)
        except (TypeError, ValueError):
            return False
        if not (1 <= parsed <= 4):
            return False

        try:
            user.active_step = parsed
            db.session.commit()
            return True
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("Erro ao atualizar active_step do utilizador %s: %s", user.id, exc)
            return False


user_service = UserService()
