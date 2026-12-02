"""C_A command parser with explicit routing for Windows shell commands."""

import shlex
from dataclasses import dataclass
from typing import Optional
from urllib.parse import urlparse

from .games import GAME_BY_SLUG
from .wiki import (
    ERROR_WIKI_PAGE_NOT_FOUND,
    format_error,
    render_wiki,
)


@dataclass(frozen=True)
class CommandResult:
    output: str
    action: Optional[str] = None
    safe_mode: Optional[bool] = None


class CommandEngine:
    COMMANDS = (
        "help", "logout", "off", "load", "winaccess <comando Windows>", "osaccess", "browse",
        "files", "bbEditor", "PAixel", "USCinfo", "SOS", "uimode",
        "update_check", ".lunar.client.files", ".minecraft.files", "implode",
        "cloud.login", "cloud.register", "cloud.logout", "cloud.refresh",
        "wiki", "start os",
    )
    SAFE_COMMANDS = {"help", "logout", "off", "osaccess", "SOS", "update_check", "wiki"}

    def execute(self, text: str, safe_mode: bool = False) -> CommandResult:
        stripped = text.strip()
        if stripped[:9].lower() == "winaccess" and (
            len(stripped) == 9 or stripped[9].isspace()
        ):
            if safe_mode:
                return CommandResult(
                    "Modo de segurança ativo: esse comando está bloqueado."
                )
            windows_command = stripped[9:].strip()
            if not windows_command:
                return CommandResult(
                    "Uso: winaccess <comando do Windows>. Exemplo: winaccess dir"
                )
            targets = {
                "editor": "editor",
                "browser": "browser",
                "files": "files",
            }
            target = targets.get(windows_command.lower())
            if target is not None:
                return CommandResult(
                    "Abrindo " + windows_command + "...", action="open:" + target
                )
            return CommandResult(
                "A executar comando do Windows...",
                action="windows_command:" + windows_command,
            )

        try:
            parts = shlex.split(text)
        except ValueError:
            return CommandResult("Sintaxe inválida: confira as aspas do comando.")
        if not parts:
            return CommandResult("")

        command = parts[0]
        arguments = parts[1:]
        if safe_mode and command not in self.SAFE_COMMANDS:
            return CommandResult("Modo de segurança ativo: esse comando está bloqueado.")

        if command == "help":
            return CommandResult("Comandos: " + ", ".join(self.COMMANDS))
        if command == "wiki":
            if len(arguments) > 1:
                return CommandResult(
                    format_error(
                        ERROR_WIKI_PAGE_NOT_FOUND,
                        "Uso: wiki [ID]",
                    )
                )
            return CommandResult(render_wiki(arguments[0] if arguments else None))
        if command == "logout":
            return CommandResult("Sessão encerrada.", action="logout")
        if command == "off":
            return CommandResult("C_A OS foi desligado.", action="shutdown")
        if command == "start":
            if len(arguments) != 1 or arguments[0].lower() != "os":
                return CommandResult("Uso: start os")
            return CommandResult(
                "A iniciar Cão Atrevido OS...", action="start_os"
            )
        if command == "osaccess":
            if len(arguments) != 1 or arguments[0] not in {"normal", "safety-mode"}:
                return CommandResult("Uso: osaccess normal | safety-mode")
            enabled = arguments[0] == "safety-mode"
            label = "ativado" if enabled else "desativado"
            return CommandResult(
                "Modo de segurança " + label + ".", safe_mode=enabled
            )
        if command == "browse":
            if len(arguments) != 1:
                return CommandResult("Uso: browse https://endereco.example")
            parsed = urlparse(arguments[0])
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                return CommandResult("Por segurança, browse aceita somente URLs http:// ou https://.")
            return CommandResult("Abrindo no navegador padrão: " + arguments[0], action="browse:" + arguments[0])
        if command == "files":
            return CommandResult("Arquivos locais do C_A OS:", action="files")
        if command == "bbEditor":
            return CommandResult("Abrindo o editor local...", action="editor")
        if command == "load":
            if not arguments:
                return CommandResult("Abrindo catálogo de jogos...", action="game_menu")
            if len(arguments) != 1:
                return CommandResult("Uso: load [guess|math]")
            slug = arguments[0].lower()
            game = GAME_BY_SLUG.get(slug)
            if game is None:
                return CommandResult(
                    "Jogo desconhecido. Disponíveis: " + ", ".join(GAME_BY_SLUG)
                )
            return CommandResult("A carregar " + game.title + "...", action="load_game:" + slug)
        if command == "PAixel":
            if not " ".join(arguments).strip():
                return CommandResult("Uso: PAixel <pergunta>")
            return CommandResult(
                "PAixel está em modo local demonstrativo; nenhum serviço de IA foi configurado."
            )
        if command == "USCinfo":
            if not arguments:
                return CommandResult("Uso: USCinfo <assunto>")
            return CommandResult(
                "USCinfo está offline. Nenhuma informação foi enviada a serviços externos."
            )
        if command == "SOS":
            return CommandResult(
                "Diagnóstico local concluído. Para uma emergência real, contate os serviços locais."
            )
        if command == "uimode":
            return CommandResult("Alternando modo de interface...", action="toggle_ui")
        if command == "update_check":
            return CommandResult(
                "A verificar atualizações no GitHub...",
                action="update_check",
            )
        if command in {".lunar.client.files", ".minecraft.files"}:
            area = "lunar" if command.startswith(".lunar") else "minecraft"
            return CommandResult("Conteúdo local de " + area + ":", action="list:" + area)
        if command == "implode":
            if len(arguments) != 1 or arguments[0].lower() not in {"true", "false"}:
                return CommandResult("Uso: implode true|false")
            if arguments[0].lower() == "true":
                return CommandResult("Enviando backup para o Firestore...", action="cloud_backup")
            return CommandResult("Criando backup local...", action="backup")
        if command in {"cloud.login", "cloud.register"}:
            if len(arguments) != 1 or "@" not in arguments[0]:
                return CommandResult("Uso: " + command + " email@example.com")
            action = "cloud_register" if command == "cloud.register" else "cloud_login"
            return CommandResult("Autenticando no Firebase...", action=action + ":" + arguments[0])
        if command == "cloud.logout":
            return CommandResult("Sessão Firebase encerrada.", action="cloud_logout")
        if command == "cloud.refresh":
            return CommandResult("Buscando snapshot no Firestore...", action="cloud_restore")
        return CommandResult("Comando desconhecido. Digite help para ver a lista disponível.")