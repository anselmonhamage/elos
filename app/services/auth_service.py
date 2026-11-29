"""Serviço de autenticação, registo de contas e gestão de palavras-passe no Elos."""

from __future__ import annotations

import logging
import re
from typing import Optional, Tuple

from sqlalchemy.exc import SQLAlchemyError

from app import db
from app.models import Role, User, UserRole
from app.utils.sanitizer import contains_xss_payload, normalize_username, sanitize_plain_text

logger = logging.getLogger(__name__)

_BASIC_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class AuthService:
    """Encapsula regras de registo, login (e-mail ou @username) e troca de senha."""

    def generate_unique_username(self, base_name: str) -> str:
        """Gera um @username único, normalizado e com comprimento mínimo de 3 caracteres."""
        base = normalize_username(base_name)
        if not base:
            base = "dev"
        if len(base) < 3:
            base = f"{base}_dev" if len(base) == 1 else f"{base}dev"

        candidate = base[:32]
        if not User.query.filter_by(username=candidate).first():
            return candidate

        stem = base[:26]
        counter = 1
        while True:
            candidate = f"{stem}{counter}"
            if not User.query.filter_by(username=candidate).first():
                return candidate
            counter += 1

    def register_user(
        self,
        *,
        name: str,
        email: str,
        password: str,
        username: Optional[str] = None,
        headline: Optional[str] = None,
    ) -> Tuple[Optional[User], Optional[str]]:
        """Regista um novo membro atribuindo o papel padrão 'user' com validação completa."""
        clean_name = sanitize_plain_text(name, max_length=100)
        if len(clean_name) < 2:
            return None, "Informe um nome válido com pelo menos 2 caracteres."

        clean_email = str(email or "").strip().lower()
        if (
            not clean_email
            or len(clean_email) > 120
            or not _BASIC_EMAIL_RE.match(clean_email)
            or contains_xss_payload(clean_email)
        ):
            return None, "Informe um endereço de e-mail válido."

        if not password or len(password) < 6:
            return None, "A senha deve ter pelo menos 6 caracteres."

        clean_headline = sanitize_plain_text(headline, max_length=140) or None if headline else None

        if User.query.filter_by(email=clean_email).first():
            return None, "Este endereço de e-mail já está registado."

        if username is not None and str(username).strip():
            clean_username = normalize_username(username)
            if len(clean_username) < 3:
                return None, "O username deve ter pelo menos 3 caracteres válidos."
            if User.query.filter_by(username=clean_username).first():
                return None, "Este @username já está em uso. Escolha outro."
        else:
            fallback_seed = clean_name or clean_email.split("@")[0]
            clean_username = self.generate_unique_username(fallback_seed)

        try:
            user = User(
                name=clean_name,
                username=clean_username,
                email=clean_email,
                headline=clean_headline,
            )
            user.set_password(password)
            db.session.add(user)
            db.session.flush()

            user_role = Role.query.filter_by(slug="user").first()
            if not user_role:
                user_role = Role(name="Membro", slug="user")
                db.session.add(user_role)
                db.session.flush()

            db.session.add(UserRole(user_id=user.id, role_id=user_role.id))
            db.session.commit()
            return user, None
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("Erro ao registar utilizador %s: %s", clean_email, exc)
            return None, "Não foi possível concluir o registo neste momento. Tente novamente."

    def authenticate(
        self,
        identifier: str,
        password: str,
    ) -> Tuple[Optional[User], Optional[str]]:
        """Autentica um utilizador por e-mail ou @username, bloqueando contas suspensas."""
        raw_identifier = str(identifier or "").strip().lower()
        if not raw_identifier or not password:
            return None, "Informe seu e-mail ou @username e sua senha."

        user: Optional[User] = None
        if "@" in raw_identifier and not raw_identifier.startswith("@"):
            user = User.query.filter_by(email=raw_identifier).first()
        else:
            clean_username = normalize_username(raw_identifier)
            if clean_username:
                user = User.query.filter_by(username=clean_username).first()

        if not user or not user.check_password(password):
            return None, "Credenciais inválidas. Verifique seu e-mail/@username e senha."

        if not user.is_active_account:
            return None, "Esta conta encontra-se suspensa ou inativa. Contacte a administração."

        return user, None

    def change_password(
        self,
        user: User,
        current_password: str,
        new_password: str,
    ) -> Tuple[bool, str]:
        """Altera a senha do utilizador validando a senha atual e requisitos mínimos."""
        if not user.check_password(current_password or ""):
            return False, "A senha atual está incorreta."

        if not new_password or len(new_password) < 6:
            return False, "A nova senha deve ter pelo menos 6 caracteres."

        if new_password == current_password:
            return False, "A nova senha deve ser diferente da senha atual."

        try:
            user.set_password(new_password)
            db.session.commit()
            return True, "Senha atualizada com sucesso."
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("Erro ao alterar senha do utilizador %s: %s", user.id, exc)
            return False, "Erro ao atualizar a senha. Tente novamente."


auth_service = AuthService()
