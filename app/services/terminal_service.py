"""Serviço de Terminal Interativo Dev por Espaço de Celebração."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from sqlalchemy.exc import SQLAlchemyError

from app import db
from app.models import CelebrationSpace, TerminalCommand, User
from app.services.follow_service import follow_service
from app.utils.sanitizer import sanitize_multiline_text, sanitize_plain_text

logger = logging.getLogger(__name__)


class TerminalService:
    """Executa comandos nativos e gere CRUD de comandos personalizados por espaço."""

    RESERVED_COMMANDS = frozenset(
        {"clear", "help", "list", "whoami", "stack", "stats", "celebrations"}
    )

    DEFAULT_COMMANDS: Dict[str, str] = {
        "help": (
            "Comandos disponíveis:\n"
            "  - poetry       : Lê a mensagem especial desta celebração\n"
            "  - whoami       : Exibe o perfil do anfitrião\n"
            "  - stack        : Lista a stack tecnológica do anfitrião\n"
            "  - stats        : Estatísticas deste espaço de celebração\n"
            "  - celebrations : Lista celebrações visíveis do anfitrião\n"
            "  - git log      : Exibe o histórico de commits da jornada\n"
            "  - status       : Verifica a saúde do sistema\n"
            "  - secret       : Ativa o modo de celebração com confetes\n"
            "  - list         : Lista todos os comandos cadastrados\n"
            "  - clear        : Limpa a tela do terminal"
        ),
        "git log": "HEAD -> main: [COMMIT] Celebrando conquistas, deploys estáveis e amizades na comunidade tech.",
        "status": "HTTP 200 OK - Self-Hosted: Ativo | Comunidade: Conectada | Uptime: 100%",
        "secret": "Modo de comemoração ativado! Deploy de boas energias concluído!",
    }

    @staticmethod
    def _can_manage(space: CelebrationSpace, actor: Optional[User]) -> bool:
        """Verifica se o ator é proprietário do espaço ou administrador."""
        if actor is None or not getattr(actor, "is_authenticated", False):
            return False
        return actor.id == space.owner_id or actor.is_admin

    def seed_default_commands(self, space: CelebrationSpace) -> None:
        """Semeia os comandos padrão do terminal para um novo espaço de celebração."""
        existing_cmds = {
            cmd.command
            for cmd in TerminalCommand.query.filter_by(space_id=space.id).all()
        }
        try:
            added = False
            for cmd_name, cmd_resp in self.DEFAULT_COMMANDS.items():
                if cmd_name not in existing_cmds:
                    db.session.add(
                        TerminalCommand(
                            space_id=space.id,
                            command=cmd_name,
                            response=cmd_resp,
                        )
                    )
                    added = True
            if added:
                db.session.commit()
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("Erro ao semear comandos padrão para espaço %s: %s", space.id, exc)

    def list_commands(self, space_id: int) -> List[TerminalCommand]:
        """Retorna os comandos personalizados persistidos para o espaço."""
        return (
            TerminalCommand.query.filter_by(space_id=space_id)
            .order_by(TerminalCommand.command.asc())
            .all()
        )

    def execute_command(
        self,
        space: CelebrationSpace,
        command_str: str,
        actor: Optional[User] = None,
    ) -> Dict[str, Any]:
        """Interpreta e executa um comando no terminal interativo do espaço."""
        raw_cmd = str(command_str or "").strip()
        if not raw_cmd:
            return {
                "success": False,
                "response": "Nenhum comando informado. Digite 'help' para ver as opções.",
            }

        cmd_lower = raw_cmd.lower()
        can_manage = self._can_manage(space, actor)

        if cmd_lower == "clear":
            return {"success": True, "response": "", "clear": True}

        if cmd_lower == "add" or cmd_lower.startswith("add "):
            return self._handle_add(space, raw_cmd, can_manage)

        if cmd_lower == "edit" or cmd_lower.startswith("edit "):
            return self._handle_edit(space, raw_cmd, can_manage)

        if cmd_lower == "delete" or cmd_lower.startswith("delete "):
            return self._handle_delete(space, raw_cmd, can_manage)

        if cmd_lower == "list":
            return self._handle_list(space, can_manage)

        if cmd_lower == "poetry":
            return {
                "success": True,
                "response": space.special_content or "Nenhuma mensagem especial configurada.",
            }

        if cmd_lower == "whoami":
            return self._handle_whoami(space)

        if cmd_lower == "stack":
            return self._handle_stack(space)

        if cmd_lower == "stats":
            return self._handle_stats(space)

        if cmd_lower == "celebrations":
            return self._handle_celebrations(space, actor, can_manage)

        db_cmd = TerminalCommand.query.filter_by(
            space_id=space.id,
            command=cmd_lower,
        ).first()
        if db_cmd:
            result: Dict[str, Any] = {"success": True, "response": db_cmd.response}
            if cmd_lower == "secret":
                result["confetti"] = True
            return result

        if cmd_lower == "help":
            return {"success": True, "response": self.DEFAULT_COMMANDS["help"]}

        safe_cmd = sanitize_plain_text(raw_cmd, max_length=60)
        return {
            "success": False,
            "response": (
                f"Comando '{safe_cmd}' não reconhecido. "
                "Digite 'help' ou 'list' para ver os comandos disponíveis."
            ),
        }

    def _handle_add(
        self,
        space: CelebrationSpace,
        raw_cmd: str,
        can_manage: bool,
    ) -> Dict[str, Any]:
        if not can_manage:
            return {
                "success": False,
                "response": "Permissão negada. Apenas o anfitrião do espaço ou um administrador pode adicionar comandos.",
            }
        parts = raw_cmd.split(None, 2)
        if len(parts) < 3:
            return {"success": False, "response": "Uso: add <comando> <resposta>"}

        target_cmd = sanitize_plain_text(parts[1], max_length=60).lower()
        target_resp = sanitize_multiline_text(parts[2], max_length=2000)
        if not target_cmd or not target_resp:
            return {"success": False, "response": "Comando e resposta não podem estar vazios."}

        if target_cmd in self.RESERVED_COMMANDS or target_cmd == "poetry":
            return {
                "success": False,
                "response": f"O comando '{target_cmd}' é reservado pelo sistema e não pode ser adicionado.",
            }

        if TerminalCommand.query.filter_by(space_id=space.id, command=target_cmd).first():
            return {
                "success": False,
                "response": f"O comando '{target_cmd}' já existe. Use 'edit {target_cmd} <nova resposta>'.",
            }

        try:
            db.session.add(
                TerminalCommand(
                    space_id=space.id,
                    command=target_cmd,
                    response=target_resp,
                )
            )
            db.session.commit()
            return {"success": True, "response": f"Comando '{target_cmd}' adicionado com sucesso."}
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("Erro ao adicionar comando '%s': %s", target_cmd, exc)
            return {"success": False, "response": "Erro ao guardar o comando."}

    def _handle_edit(
        self,
        space: CelebrationSpace,
        raw_cmd: str,
        can_manage: bool,
    ) -> Dict[str, Any]:
        if not can_manage:
            return {
                "success": False,
                "response": "Permissão negada. Apenas o anfitrião do espaço ou um administrador pode editar comandos.",
            }
        parts = raw_cmd.split(None, 2)
        if len(parts) < 3:
            return {"success": False, "response": "Uso: edit <comando> <nova resposta>"}

        target_cmd = sanitize_plain_text(parts[1], max_length=60).lower()
        target_resp = sanitize_multiline_text(parts[2], max_length=5000)
        if not target_cmd or not target_resp:
            return {"success": False, "response": "Comando e nova resposta não podem estar vazios."}

        if target_cmd == "poetry":
            try:
                space.special_content = target_resp
                db.session.commit()
                return {
                    "success": True,
                    "response": "Mensagem especial (poetry) atualizada com sucesso.",
                }
            except SQLAlchemyError as exc:
                db.session.rollback()
                logger.error("Erro ao editar poetry no espaço %s: %s", space.id, exc)
                return {"success": False, "response": "Erro ao atualizar mensagem especial."}

        if target_cmd in self.RESERVED_COMMANDS:
            return {
                "success": False,
                "response": f"O comando '{target_cmd}' é reservado e não pode ser editado.",
            }

        existing = TerminalCommand.query.filter_by(
            space_id=space.id,
            command=target_cmd,
        ).first()
        if not existing:
            return {"success": False, "response": f"Comando '{target_cmd}' não encontrado."}

        try:
            existing.response = target_resp[:2000]
            db.session.commit()
            return {"success": True, "response": f"Comando '{target_cmd}' atualizado com sucesso."}
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("Erro ao editar comando '%s': %s", target_cmd, exc)
            return {"success": False, "response": "Erro ao atualizar o comando."}

    def _handle_delete(
        self,
        space: CelebrationSpace,
        raw_cmd: str,
        can_manage: bool,
    ) -> Dict[str, Any]:
        if not can_manage:
            return {
                "success": False,
                "response": "Permissão negada. Apenas o anfitrião do espaço ou um administrador pode remover comandos.",
            }
        parts = raw_cmd.split(None, 1)
        if len(parts) < 2:
            return {"success": False, "response": "Uso: delete <comando>"}

        target_cmd = sanitize_plain_text(parts[1], max_length=60).lower()
        if target_cmd in self.RESERVED_COMMANDS or target_cmd == "poetry":
            return {
                "success": False,
                "response": f"O comando '{target_cmd}' é reservado e não pode ser removido.",
            }

        existing = TerminalCommand.query.filter_by(
            space_id=space.id,
            command=target_cmd,
        ).first()
        if not existing:
            return {"success": False, "response": f"Comando '{target_cmd}' não encontrado."}

        try:
            db.session.delete(existing)
            db.session.commit()
            return {"success": True, "response": f"Comando '{target_cmd}' removido com sucesso."}
        except SQLAlchemyError as exc:
            db.session.rollback()
            logger.error("Erro ao remover comando '%s': %s", target_cmd, exc)
            return {"success": False, "response": "Erro ao remover o comando."}

    def _handle_list(self, space: CelebrationSpace, can_manage: bool) -> Dict[str, Any]:
        builtin_cmds = sorted(self.RESERVED_COMMANDS | {"poetry"})
        custom_cmds = [cmd.command for cmd in self.list_commands(space.id)]
        custom_only = [c for c in custom_cmds if c not in builtin_cmds]

        lines = [
            f"Comandos nativos: {', '.join(builtin_cmds)}",
            f"Comandos do espaço: {', '.join(custom_only) if custom_only else '(nenhum)'}",
        ]
        if can_manage:
            lines.append(
                "\nGestão (anfitrião/admin): "
                "add <cmd> <resp> | edit <cmd> <resp> | edit poetry <texto> | delete <cmd>"
            )
        return {"success": True, "response": "\n".join(lines)}

    @staticmethod
    def _handle_whoami(space: CelebrationSpace) -> Dict[str, Any]:
        owner = space.owner
        if not owner:
            return {"success": True, "response": "Anfitrião desconhecido."}
        lines = [
            f"Nome     : {owner.name}",
            f"Username : @{owner.username}",
            f"Cargo    : {owner.headline or 'Profissional de Tecnologia'}",
            f"Local    : {owner.location or 'Comunidade Elos'}",
        ]
        return {"success": True, "response": "\n".join(lines)}

    @staticmethod
    def _handle_stack(space: CelebrationSpace) -> Dict[str, Any]:
        owner = space.owner
        stack = owner.tech_stack_list if owner else []
        if not stack:
            return {
                "success": True,
                "response": "Nenhuma tecnologia listada na stack do anfitrião ainda.",
            }
        return {
            "success": True,
            "response": f"Stack de @{owner.username}: " + " · ".join(stack),
        }

    @staticmethod
    def _handle_stats(space: CelebrationSpace) -> Dict[str, Any]:
        wishes_count = space.wishes.count()
        owner_total = CelebrationSpace.query.filter_by(
            owner_id=space.owner_id,
            is_archived=False,
        ).count()
        lines = [
            f"Espaço          : {space.title}",
            f"Ocasião         : {space.occasion_type}",
            f"Visibilidade    : {space.visibility}",
            f"Felicitações    : {wishes_count}",
            f"Total do perfil : {owner_total} celebração(ões)",
        ]
        return {"success": True, "response": "\n".join(lines)}

    @staticmethod
    def _handle_celebrations(
        space: CelebrationSpace,
        actor: Optional[User],
        can_manage: bool,
    ) -> Dict[str, Any]:
        query = CelebrationSpace.query.filter_by(
            owner_id=space.owner_id,
            is_archived=False,
        )
        if not can_manage:
            is_follower = (
                actor is not None
                and getattr(actor, "is_authenticated", False)
                and follow_service.is_following(actor.id, space.owner_id)
            )
            allowed_vis = ["public", "followers"] if is_follower else ["public"]
            query = query.filter(
                db.or_(
                    CelebrationSpace.visibility.in_(allowed_vis),
                    CelebrationSpace.id == space.id,
                )
            )

        spaces = query.order_by(CelebrationSpace.created_at.desc()).all()
        if not spaces:
            return {"success": True, "response": "Nenhuma celebração visível encontrada."}

        lines = ["Celebrações visíveis do anfitrião:"]
        for sp in spaces:
            marker = " (atual)" if sp.id == space.id else ""
            lines.append(f"  - {sp.title} [{sp.occasion_type}] -> /s/{sp.slug}{marker}")
        return {"success": True, "response": "\n".join(lines)}


terminal_service = TerminalService()
