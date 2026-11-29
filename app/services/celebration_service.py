"""Serviço de Espaços de Celebração, controlo de privacidade e galeria local."""

from __future__ import annotations

import logging
import secrets
from datetime import date
from typing import Any, Dict, Iterable, List, Optional, Tuple

from sqlalchemy import and_, or_
from sqlalchemy.exc import SQLAlchemyError

from app import db
from app.models import (
    OCCASION_TYPES,
    VISIBILITY_CHOICES,
    WHO_CAN_WISH_CHOICES,
    CelebrationSpace,
    User,
)
from app.services.follow_service import follow_service
from app.services.storage_service import StorageError, storage_service
from app.services.terminal_service import terminal_service
from app.utils.env_parser import parse_bool
from app.utils.pagination import paginate_query
from app.utils.sanitizer import sanitize_multiline_text, sanitize_plain_text, slugify

logger = logging.getLogger(__name__)

ALLOWED_IMAGE_FITS = ("contain", "cover", "scale-down")


class CelebrationService:
    """Gere criação, edição, privacidade, convites, galeria e listagem de celebrações."""

    @staticmethod
    def _is_authenticated(user: Optional[User]) -> bool:
        return (
            user is not None
            and bool(getattr(user, "is_authenticated", False))
            and getattr(user, "id", None) is not None
        )

    @staticmethod
    def _parse_event_date(raw_value: Any) -> Tuple[bool, Optional[date], str]:
        if raw_value is None or raw_value == "":
            return True, None, ""
        if isinstance(raw_value, date):
            return True, raw_value, ""
        try:
            parsed = date.fromisoformat(str(raw_value).strip())
            return True, parsed, ""
        except ValueError:
            return False, None, "Data do evento inválida. Utilize o formato AAAA-MM-DD."

    def can_view_space(
        self,
        space: Optional[CelebrationSpace],
        viewer: Optional[User],
        invite_token: Optional[str] = None,
    ) -> bool:
        """Verifica se o observador tem autorização para visualizar um espaço."""
        if space is None:
            return False

        if space.visibility == "public":
            return True

        if self._is_authenticated(viewer):
            assert viewer is not None
            if viewer.id == space.owner_id or viewer.is_admin:
                return True

        if (
            invite_token
            and space.invite_token
            and secrets.compare_digest(str(invite_token).strip(), space.invite_token)
        ):
            return True

        if space.visibility == "followers" and self._is_authenticated(viewer):
            assert viewer is not None
            return follow_service.is_following(viewer.id, space.owner_id)

        return False

    def can_edit_space(
        self,
        space: Optional[CelebrationSpace],
        viewer: Optional[User],
    ) -> bool:
        """Verifica se o utilizador pode editar o espaço (dono, admin ou writer em destaque)."""
        if space is None or not self._is_authenticated(viewer):
            return False
        assert viewer is not None
        if viewer.id == space.owner_id or viewer.is_admin:
            return True
        if space.is_featured and viewer.is_writer:
            return True
        return False

    def can_wish_in_space(
        self,
        space: Optional[CelebrationSpace],
        viewer: Optional[User],
        invite_token: Optional[str] = None,
    ) -> Tuple[bool, str]:
        """Valida se o utilizador pode publicar uma felicitação no mural do espaço."""
        if space is None:
            return False, "Espaço de celebração não encontrado."

        if space.is_archived:
            return False, "Este espaço de celebração está arquivado e não aceita novas felicitações."

        if not self._is_authenticated(viewer):
            return False, "Faça login para enviar uma felicitação."
        assert viewer is not None

        if not self.can_view_space(space, viewer, invite_token=invite_token):
            return False, "Você não tem permissão para aceder a este espaço de celebração."

        if viewer.id == space.owner_id or viewer.is_admin:
            return True, ""

        if space.who_can_wish == "authenticated":
            return True, ""

        if space.who_can_wish == "followers":
            if follow_service.is_following(viewer.id, space.owner_id):
                return True, ""
            return False, "Apenas seguidores aceitos do anfitrião podem enviar felicitações neste espaço."

        if space.who_can_wish == "writers_only":
            if viewer.is_writer:
                return True, ""
            return False, "Apenas escritores autorizados e o anfitrião podem enviar felicitações neste espaço."

        return False, "Não é permitido enviar felicitações neste espaço."

    def generate_unique_slug(self, title: str) -> str:
        """Gera um slug único de URL a partir do título do espaço."""
        base = slugify(title, max_length=80)
        if not CelebrationSpace.query.filter_by(slug=base).first():
            return base

        counter = 2
        stem = base[:88]
        while True:
            candidate = f"{stem}-{counter}"
            if not CelebrationSpace.query.filter_by(slug=candidate).first():
                return candidate
            counter += 1

    def create_space(
        self,
        owner: User,
        data: Dict[str, Any],
    ) -> Tuple[Optional[CelebrationSpace], Optional[str]]:
        """Cria um novo espaço de celebração e semeia os comandos padrão do terminal."""
        title = sanitize_plain_text(data.get("title"), max_length=180)
        if len(title) < 3:
            return None, "O título da celebração deve ter pelo menos 3 caracteres."

        subtitle = sanitize_plain_text(data.get("subtitle"), max_length=280) or None

        occasion_type = str(data.get("occasion_type") or "birthday").strip().lower()
        if occasion_type not in OCCASION_TYPES:
            return None, "Tipo de ocasião inválido."

        visibility = str(data.get("visibility") or "public").strip().lower()
        if visibility not in VISIBILITY_CHOICES:
            return None, "Configuração de visibilidade inválida."

        who_can_wish = str(data.get("who_can_wish") or "authenticated").strip().lower()
        if who_can_wish not in WHO_CAN_WISH_CHOICES:
            return None, "Regra de participação no mural inválida."

        ok_date, parsed_date, date_err = self._parse_event_date(data.get("event_date"))
        if not ok_date:
            return None, date_err

        welcome_title = sanitize_plain_text(data.get("welcome_title"), max_length=200) or title
        welcome_content = (
            sanitize_multiline_text(data.get("welcome_content"), max_length=2000)
            or "Sejam bem-vindos a este espaço de celebração no Elos!"
        )
        special_title = sanitize_plain_text(data.get("special_title"), max_length=200) or "Mensagem Especial"
        special_content = (
            sanitize_multiline_text(data.get("special_content"), max_length=5000)
            or "Celebrando conquistas, aprendizados e conexões inesquecíveis na comunidade tech!"
        )
        terminal_enabled = parse_bool(data.get("terminal_enabled"), default=True)

        slug = self.generate_unique_slug(title)

        try:
            space = CelebrationSpace(
                owner_id=owner.id,
                slug=slug,
                title=title,
                subtitle=subtitle,
                occasion_type=occasion_type,
                event_date=parsed_date,
                visibility=visibility,
                who_can_wish=who_can_wish,
                welcome_title=welcome_title,
                welcome_content=welcome_content,
                special_title=special_title,
                special_content=special_content,
                terminal_enabled=terminal_enabled,
            )
            db.session.add(space)
            db.session.commit()
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("Erro ao criar espaço de celebração para %s: %s", owner.id, exc)
            return None, "Não foi possível criar o espaço de celebração."

        terminal_service.seed_default_commands(space)
        return space, None

    def get_by_slug(self, slug: str) -> Optional[CelebrationSpace]:
        """Obtém um espaço de celebração pelo seu slug."""
        clean = str(slug or "").strip().lower()
        if not clean:
            return None
        return CelebrationSpace.query.filter_by(slug=clean).first()

    def get_featured_or_default_space(self) -> Optional[CelebrationSpace]:
        """Retorna o espaço público em destaque ou o espaço público mais recente."""
        featured = (
            CelebrationSpace.query.filter_by(
                is_featured=True,
                visibility="public",
                is_archived=False,
            )
            .order_by(CelebrationSpace.created_at.desc(), CelebrationSpace.id.desc())
            .first()
        )
        if featured:
            return featured
        return (
            CelebrationSpace.query.filter_by(
                visibility="public",
                is_archived=False,
            )
            .order_by(CelebrationSpace.created_at.desc(), CelebrationSpace.id.desc())
            .first()
        )

    def update_space_settings(
        self,
        space: CelebrationSpace,
        actor: User,
        data: Dict[str, Any],
    ) -> Tuple[bool, str]:
        """Atualiza metadados, privacidade e regras do espaço de celebração."""
        if not self.can_edit_space(space, actor):
            return False, "Não tem permissão para editar este espaço de celebração."

        updates: Dict[str, Any] = {}

        if "title" in data:
            title = sanitize_plain_text(data.get("title"), max_length=180)
            if len(title) < 3:
                return False, "O título da celebração deve ter pelo menos 3 caracteres."
            updates["title"] = title

        if "subtitle" in data:
            updates["subtitle"] = sanitize_plain_text(data.get("subtitle"), max_length=280) or None

        if "occasion_type" in data:
            occasion = str(data.get("occasion_type") or "").strip().lower()
            if occasion not in OCCASION_TYPES:
                return False, "Tipo de ocasião inválido."
            updates["occasion_type"] = occasion

        if "visibility" in data:
            visibility = str(data.get("visibility") or "").strip().lower()
            if visibility not in VISIBILITY_CHOICES:
                return False, "Configuração de visibilidade inválida."
            updates["visibility"] = visibility

        if "who_can_wish" in data:
            who_can_wish = str(data.get("who_can_wish") or "").strip().lower()
            if who_can_wish not in WHO_CAN_WISH_CHOICES:
                return False, "Regra de participação no mural inválida."
            updates["who_can_wish"] = who_can_wish

        if "event_date" in data:
            ok_date, parsed_date, date_err = self._parse_event_date(data.get("event_date"))
            if not ok_date:
                return False, date_err
            updates["event_date"] = parsed_date

        if "terminal_enabled" in data:
            updates["terminal_enabled"] = parse_bool(data.get("terminal_enabled"), default=True)

        if "is_archived" in data:
            updates["is_archived"] = parse_bool(data.get("is_archived"), default=False)

        try:
            for field, val in updates.items():
                setattr(space, field, val)
            db.session.commit()
            return True, "Configurações do espaço atualizadas com sucesso."
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("Erro ao atualizar configurações do espaço %s: %s", space.id, exc)
            return False, "Erro ao guardar configurações do espaço."

    def update_welcome_section(
        self,
        space: CelebrationSpace,
        actor: User,
        *,
        title: str,
        content: str,
        image_fit: str = "contain",
        uploaded_files: Optional[Iterable[Any]] = None,
        append_images: bool = True,
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """Atualiza título, texto de boas-vindas e imagens da galeria do espaço."""
        if not self.can_edit_space(space, actor):
            return False, "Não tem permissão para editar este espaço.", {}

        clean_title = sanitize_plain_text(title, max_length=200)
        clean_content = sanitize_multiline_text(content, max_length=2000)
        if not clean_title or not clean_content:
            return False, "Título e conteúdo de boas-vindas são obrigatórios.", {}

        clean_fit = image_fit if image_fit in ALLOWED_IMAGE_FITS else "contain"

        files_list: List[Any] = []
        if uploaded_files is not None:
            if hasattr(uploaded_files, "filename"):
                files_list = [uploaded_files]
            else:
                files_list = list(uploaded_files)

        new_urls: List[str] = []
        for file_obj in files_list:
            if not file_obj or not getattr(file_obj, "filename", ""):
                continue
            try:
                saved_url = storage_service.save_image(
                    file_obj,
                    subdir="spaces",
                    unique_prefix="hero_",
                )
                new_urls.append(saved_url)
            except StorageError as exc:
                for created_url in new_urls:
                    storage_service.delete_file(created_url)
                return False, str(exc), {}

        existing_images = space.get_images_list()
        to_delete_after: List[str] = []
        if new_urls:
            if append_images:
                final_images = existing_images + new_urls
            else:
                final_images = list(new_urls)
                to_delete_after = existing_images
        else:
            final_images = existing_images

        try:
            space.welcome_title = clean_title
            space.welcome_content = clean_content
            space.image_fit = clean_fit
            space.set_images_list(final_images)
            db.session.commit()
        except SQLAlchemyError as exc:
            db.session.rollback()
            for created_url in new_urls:
                storage_service.delete_file(created_url)
            logger.error("Erro ao atualizar secção de boas-vindas do espaço %s: %s", space.id, exc)
            return False, "Erro ao atualizar secção de boas-vindas.", {}

        for old_url in to_delete_after:
            storage_service.delete_file(old_url)

        return (
            True,
            "Secção de boas-vindas atualizada com sucesso.",
            {"images_urls": final_images, "image_fit": clean_fit},
        )

    def delete_welcome_image(
        self,
        space: CelebrationSpace,
        actor: User,
        image_url: str,
    ) -> Tuple[bool, str, List[str]]:
        """Remove uma imagem específica da galeria local do espaço."""
        current_images = space.get_images_list()
        if not self.can_edit_space(space, actor):
            return False, "Não tem permissão para remover imagens deste espaço.", current_images

        if image_url not in current_images:
            return False, "Imagem não encontrada na galeria deste espaço.", current_images

        updated_images = [img for img in current_images if img != image_url]
        try:
            space.set_images_list(updated_images)
            db.session.commit()
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("Erro ao remover imagem do espaço %s: %s", space.id, exc)
            return False, "Erro ao remover imagem da galeria.", current_images

        storage_service.delete_file(image_url)
        return True, "Imagem removida da galeria com sucesso.", updated_images

    def update_special_message(
        self,
        space: CelebrationSpace,
        actor: User,
        *,
        title: str,
        content: str,
    ) -> Tuple[bool, str]:
        """Atualiza o título e o conteúdo da mensagem especial (Passo 2)."""
        if not self.can_edit_space(space, actor):
            return False, "Não tem permissão para editar este espaço."

        clean_title = sanitize_plain_text(title, max_length=200)
        clean_content = sanitize_multiline_text(content, max_length=5000)
        if not clean_title or not clean_content:
            return False, "Título e conteúdo da mensagem especial são obrigatórios."

        try:
            space.special_title = clean_title
            space.special_content = clean_content
            db.session.commit()
            return True, "Mensagem especial atualizada com sucesso."
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("Erro ao atualizar mensagem especial do espaço %s: %s", space.id, exc)
            return False, "Erro ao atualizar mensagem especial."

    def regenerate_invite_token(
        self,
        space: CelebrationSpace,
        actor: User,
    ) -> Tuple[bool, str, Optional[str]]:
        """Regenera o token secreto de convite (apenas proprietário ou admin)."""
        if not self._is_authenticated(actor) or (actor.id != space.owner_id and not actor.is_admin):
            return False, "Apenas o proprietário ou um administrador pode regenerar o convite.", None

        new_token = secrets.token_urlsafe(16)
        try:
            space.invite_token = new_token
            db.session.commit()
            return True, "Token de convite regenerado com sucesso.", new_token
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("Erro ao regenerar token do espaço %s: %s", space.id, exc)
            return False, "Erro ao regenerar o link de convite.", None

    def delete_space(
        self,
        space: CelebrationSpace,
        actor: User,
    ) -> Tuple[bool, str]:
        """Elimina um espaço de celebração e remove as suas imagens locais."""
        if not self._is_authenticated(actor) or (actor.id != space.owner_id and not actor.is_admin):
            return False, "Apenas o proprietário ou um administrador pode eliminar este espaço."

        images = space.get_images_list()
        try:
            db.session.delete(space)
            db.session.commit()
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("Erro ao eliminar espaço %s: %s", space.id, exc)
            return False, "Erro ao eliminar espaço de celebração."

        for img in images:
            storage_service.delete_file(img)

        return True, "Espaço de celebração eliminado com sucesso."

    def list_visible_spaces(
        self,
        viewer: Optional[User],
        *,
        scope: str = "explore",
        owner_id: Optional[int] = None,
        occasion_type: Optional[str] = None,
        search: Optional[str] = None,
        page: int = 1,
        per_page: int = 12,
    ) -> Dict[str, Any]:
        """Lista espaços paginados (`items: List[CelebrationSpace]`) aplicando estritamente privacidade."""
        safe_per_page = max(1, min(int(per_page or 12), 50))
        empty_page: Dict[str, Any] = {
            "items": [],
            "page": 1,
            "per_page": safe_per_page,
            "total": 0,
            "pages": 1,
            "has_next": False,
            "has_prev": False,
        }

        viewer_id = viewer.id if self._is_authenticated(viewer) else None
        is_admin = bool(viewer.is_admin) if (viewer_id is not None and viewer is not None) else False

        query = CelebrationSpace.query.filter(CelebrationSpace.is_archived.is_(False))

        if owner_id is not None:
            query = query.filter(CelebrationSpace.owner_id == owner_id)
            if viewer_id == owner_id or is_admin:
                pass
            elif viewer_id is not None and follow_service.is_following(viewer_id, owner_id):
                query = query.filter(CelebrationSpace.visibility.in_(["public", "followers"]))
            else:
                query = query.filter(CelebrationSpace.visibility == "public")
        elif scope == "mine":
            if viewer_id is None:
                return empty_page
            query = query.filter(CelebrationSpace.owner_id == viewer_id)
        elif scope == "following":
            if viewer_id is None:
                return empty_page
            following_ids = follow_service.get_following_ids(viewer_id)
            conditions = [CelebrationSpace.owner_id == viewer_id]
            if following_ids:
                conditions.append(
                    and_(
                        CelebrationSpace.owner_id.in_(following_ids),
                        CelebrationSpace.visibility.in_(["public", "followers"]),
                    )
                )
            query = query.filter(or_(*conditions))
        else:
            # scope == "explore" ou padrão: estritamente espaços públicos
            query = query.filter(CelebrationSpace.visibility == "public")

        if occasion_type and occasion_type in OCCASION_TYPES:
            query = query.filter(CelebrationSpace.occasion_type == occasion_type)

        if search:
            clean_search = sanitize_plain_text(search, max_length=100)
            if clean_search:
                pattern = f"%{clean_search}%"
                query = query.filter(
                    or_(
                        CelebrationSpace.title.ilike(pattern),
                        CelebrationSpace.subtitle.ilike(pattern),
                        CelebrationSpace.welcome_content.ilike(pattern),
                    )
                )

        query = query.order_by(
            CelebrationSpace.is_featured.desc(),
            CelebrationSpace.created_at.desc(),
            CelebrationSpace.id.desc(),
        )
        return paginate_query(query, page=page, per_page=safe_per_page)


celebration_service = CelebrationService()
