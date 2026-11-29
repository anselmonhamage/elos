"""Serviço administrativo (métricas globais, RBAC, moderação e destaques)."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import or_
from sqlalchemy.exc import SQLAlchemyError

from app import db
from app.models import (
    AppSetting,
    CelebrationSpace,
    DevPost,
    Follow,
    Role,
    User,
    UserRole,
    Wish,
)
from app.utils.sanitizer import sanitize_plain_text

logger = logging.getLogger(__name__)


class AdminService:
    """Encapsula operações administrativas da instância self-hosted Elos."""

    def get_platform_metrics(self) -> Dict[str, Any]:
        """Retorna métricas agregadas de utilização da plataforma."""
        return {
            "total_users": User.query.count(),
            "active_users": User.query.filter_by(is_active_account=True).count(),
            "total_spaces": CelebrationSpace.query.count(),
            "public_spaces": CelebrationSpace.query.filter_by(
                visibility="public",
                is_archived=False,
            ).count(),
            "total_wishes": Wish.query.count(),
            "total_posts": DevPost.query.count(),
            "total_follows": Follow.query.filter_by(status="accepted").count(),
            "pending_follows": Follow.query.filter_by(status="pending").count(),
            "global_terminal_enabled": self.get_global_terminal_enabled(),
        }

    def list_users(self, search: Optional[str] = None) -> List[Dict[str, Any]]:
        """Lista utilizadores com metadados administrativos e filtro opcional de pesquisa."""
        query = User.query
        if search:
            clean = sanitize_plain_text(search, max_length=100)
            if clean:
                pattern = f"%{clean}%"
                query = query.filter(
                    or_(
                        User.name.ilike(pattern),
                        User.username.ilike(pattern),
                        User.email.ilike(pattern),
                    )
                )

        users = query.order_by(User.created_at.desc(), User.id.desc()).all()
        items: List[Dict[str, Any]] = []
        for member in users:
            payload = member.to_dict(include_email=True)
            payload["is_active_account"] = member.is_active_account
            payload["spaces_count"] = member.celebration_spaces.count()
            payload["posts_count"] = member.posts.count()
            payload["wishes_count"] = member.wishes.count()
            items.append(payload)
        return items

    def toggle_writer_role(self, target_user_id: int) -> Tuple[bool, str, Dict[str, Any]]:
        """Atribui ou remove o papel RBAC 'writer' de um utilizador."""
        target = db.session.get(User, target_user_id)
        if not target:
            return False, "Utilizador não encontrado.", {}

        try:
            writer_role = Role.query.filter_by(slug="writer").first()
            if not writer_role:
                writer_role = Role(name="Escritor", slug="writer")
                db.session.add(writer_role)
                db.session.flush()

            existing = UserRole.query.filter_by(
                user_id=target.id,
                role_id=writer_role.id,
            ).first()
            if existing:
                db.session.delete(existing)
                action_msg = f"Papel de Escritor removido de @{target.username}."
            else:
                db.session.add(UserRole(user_id=target.id, role_id=writer_role.id))
                action_msg = f"Papel de Escritor atribuído a @{target.username}."

            db.session.commit()
            db.session.refresh(target)
            return (
                True,
                action_msg,
                {
                    "user_id": target.id,
                    "is_writer": target.is_writer,
                    "roles": [role.slug for role in target.roles],
                },
            )
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("Erro ao alternar papel writer do utilizador %s: %s", target_user_id, exc)
            return False, "Erro ao alterar o papel de escritor.", {}

    def toggle_user_active(
        self,
        target_user_id: int,
        actor_id: int,
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """Suspende ou reativa uma conta de membro (bloqueando auto-suspensão e admins)."""
        if target_user_id == actor_id:
            return False, "Você não pode suspender a sua própria conta.", {}

        target = db.session.get(User, target_user_id)
        if not target:
            return False, "Utilizador não encontrado.", {}

        if target.is_admin:
            return False, "Não é permitido suspender a conta de outro administrador.", {}

        try:
            target.is_active_account = not target.is_active_account
            db.session.commit()
            status_label = "reativada" if target.is_active_account else "suspensa"
            return (
                True,
                f"Conta de @{target.username} {status_label} com sucesso.",
                {
                    "user_id": target.id,
                    "is_active_account": target.is_active_account,
                },
            )
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("Erro ao alternar estado ativo do utilizador %s: %s", target_user_id, exc)
            return False, "Erro ao alterar o estado da conta.", {}

    def get_global_terminal_enabled(self) -> bool:
        """Retorna se o terminal interativo está globalmente ativado na instância."""
        setting = AppSetting.query.filter_by(key="global_terminal_enabled").first()
        if not setting:
            return True
        return setting.value.strip().lower() == "true"

    def toggle_global_terminal(self) -> Tuple[bool, str, bool]:
        """Alterna o interruptor global do terminal interativo da plataforma."""
        try:
            setting = AppSetting.query.filter_by(key="global_terminal_enabled").first()
            if not setting:
                new_value = False
                setting = AppSetting(key="global_terminal_enabled", value="false")
                db.session.add(setting)
            else:
                current = setting.value.strip().lower() == "true"
                new_value = not current
                setting.value = "true" if new_value else "false"

            db.session.commit()
            msg = (
                "Terminal interativo global ativado."
                if new_value
                else "Terminal interativo global desativado."
            )
            return True, msg, new_value
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("Erro ao alternar terminal global: %s", exc)
            return False, "Erro ao alterar configuração global do terminal.", self.get_global_terminal_enabled()

    def toggle_featured_space(self, space_id: int) -> Tuple[bool, str, bool]:
        """Destaca ou remove o destaque de um espaço público de celebração."""
        space = db.session.get(CelebrationSpace, space_id)
        if not space:
            return False, "Espaço de celebração não encontrado.", False

        if not space.is_featured and space.visibility != "public":
            return False, "Apenas espaços públicos podem ser destacados na plataforma.", False

        try:
            space.is_featured = not space.is_featured
            db.session.commit()
            msg = (
                f"Espaço '{space.title}' destacado com sucesso."
                if space.is_featured
                else f"Destaque removido de '{space.title}'."
            )
            return True, msg, space.is_featured
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("Erro ao alternar destaque do espaço %s: %s", space_id, exc)
            return False, "Erro ao atualizar destaque do espaço.", space.is_featured


admin_service = AdminService()
