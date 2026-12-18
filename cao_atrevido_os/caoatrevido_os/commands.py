"""C_A command parser with explicit routing for Windows shell commands."""

import difflib
import shlex
from dataclasses import dataclass
from typing import Callable, List, Optional, Tuple
from urllib.parse import urlparse

from .admin import (
    PROFILE_BIO_MAX,
    PROFILE_DISPLAY_NAME_MAX,
    PROFILE_DISPLAY_NAME_MIN,
    PUNISHMENT_TYPES,
    PREMIUM_LEVELS,
    is_valid_minecraft_name,
    is_valid_nick,
    is_valid_premium_uid,
    is_valid_punishment_reason,
)
from .app_store import is_valid_app_id
from .games import GAME_BY_SLUG, PPT_CHOICES
from .chat import GENERAL_CHANNEL, MAX_MESSAGE_LENGTH
from .multiplayer import is_valid_session_code
from .themes import PALETTE, is_valid_accent_key
from .languages import (
    DEFAULT_LANGUAGE,
    SUPPORTED_LANGUAGES,
    normalize_language,
    translate,
)
from .wiki import (
    ERROR_WIKI_PAGE_NOT_FOUND,
    bundled_pages,
    format_error,
    render_wiki,
)


@dataclass(frozen=True)
class CommandResult:
    output: str
    action: Optional[str] = None
    safe_mode: Optional[bool] = None


def is_valid_uid_or_nick(value: str) -> bool:
    """True for a raw Firebase UID or an @nick argument.

    People are found by the @nick the site assigns them
    (``friends add @maria``); a raw UID still works everywhere
    it did. The engine only checks the shape — resolving an
    @nick to a UID needs the network, so cli.py does it.
    """
    if value.startswith("@"):
        return is_valid_nick(value[1:].lower())
    return is_valid_premium_uid(value)


class CommandEngine:
    def __init__(
        self,
        wiki_pages: Optional[Callable[[], List[dict]]] = None,
        wiki_refresh: Optional[Callable[[], Tuple[bool, int, str]]] = None,
        is_admin: Optional[Callable[[], bool]] = None,
        language_fn: Optional[Callable[[], str]] = None,
        is_premium: Optional[Callable[[], bool]] = None,
    ) -> None:
        # Pages to show: the synced site wiki when the caller provides
        # one, else the bundled pages from wiki.py (always offline).
        # wiki_refresh, when given, fetches the site wiki and returns
        # (ok, page_count, message); it never raises.
        self._wiki_pages = wiki_pages
        self._wiki_refresh = wiki_refresh
        # is_admin, when given, says whether the signed-in Firebase
        # user is the admin (by UID). It is called on every use, so
        # the admin commands appear and disappear with the session.
        self._is_admin = is_admin
        # is_premium, when given, says whether the signed-in account
        # is Premium or Premium Plus (the tier from
        # admin.compute_premium_tier). It is called on every use, so
        # the premium commands appear and disappear with the session,
        # exactly like the admin ones.
        self._is_premium = is_premium
        # language_fn, when given, says which language the session
        # is in (the account's setting, see languages.py). It is
        # called on every use, so the engine's own messages switch
        # with the session. Without it, Portuguese is used.
        self._language_fn = language_fn

    def _admin(self) -> bool:
        if self._is_admin is None:
            return False
        try:
            return bool(self._is_admin())
        except Exception:
            return False

    def _premium(self) -> bool:
        if self._is_premium is None:
            return False
        try:
            return bool(self._is_premium())
        except Exception:
            return False

    def _language(self) -> str:
        if self._language_fn is None:
            return DEFAULT_LANGUAGE
        try:
            return normalize_language(self._language_fn())
        except Exception:
            return DEFAULT_LANGUAGE

    def _t(self, key: str, **values) -> str:
        """One translated string for this engine's own messages."""
        return translate(key, self._language(), **values)

    def _active_wiki_pages(self) -> List[dict]:
        if self._wiki_pages is None:
            return bundled_pages()
        try:
            return self._wiki_pages()
        except Exception:
            return bundled_pages()

    COMMAND_DESCRIPTIONS = {
        "help [comando]": "Lista os comandos ou mostra a ajuda de um comando.",
        "wiki [página|ID]": "Abre guias de utilização ou artigos de erros.",
        "wiki update": "Atualiza a wiki guardada a partir do site.",
        "history [1-100]": "Mostra os comandos e resultados recentes.",
        "clear | cls": "Limpa o ecrã do terminal.",
        "logout": "Termina a sessão atual.",
        "off": "Fecha C_A OS.",
        "lock": "Bloqueia a sessão (pede a palavra-passe local para continuar).",
        "lock timeout <minutos>": "Mostra ou muda o tempo de bloqueio automático (0 a 480 minutos; 0 desativa).",
        "language [pt|en]": "Mostra ou muda o idioma da conta (pt ou en). O idioma segue a conta no site, no terminal e no ambiente de trabalho.",
        "perfil [nome <nome>|bio <texto>|cor <cor>|nick <nick>|minecraft <nome|->]": "Mostra ou edita o teu perfil (nome a mostrar, bio, @nick, nome Minecraft da foto e cor de destaque; a cor é só para Premium e Premium Plus).",
        "osaccess [normal|safety-mode]": "Consulta ou altera o modo de segurança.",
        "browse <URL>": "Abre um endereço HTTP ou HTTPS no browser predefinido.",
        "appstore [list|installed|install <id>|uninstall <id>]": (
            "Lista, instala, desinstala ou consulta aplicações opcionais."
        ),
        "pixlet-go [update]": "Abre ou atualiza o browser Pixlet-Go.",
        "files": "Lista os ficheiros do espaço de trabalho local.",
        "search <texto>": "Procura texto nos ficheiros da workspace.",
        "bbEditor": "Abre o editor de notas local.",
        "load [guess|math]": "Abre os jogos ou inicia um jogo disponível.",
        "multiplayer [host|open|join <código>|board <código>|play <código> <1-9>|leave <código>]": "Jogo do galo em multijogador com um amigo, pela Realtime Database.",
        "friends [requests|add <@nick>|accept <@nick>|decline <@nick>|remove <@nick>]": "Lista os amigos e gere os pedidos de amizade (pelo @nick, ou pelo UID Firebase).",
        "chat [geral|<@nick> [mensagem]]": "Conversa no terminal com os amigos (canal geral ou mensagem direta), pela Realtime Database.",
        "winaccess <comando Windows>": "Executa um comando Windows; bloqueado no modo de segurança.",
        "PAixel [pergunta]": "Pergunta à PAixel AI (sem conta, via Pollinations).",
        "USCinfo [estado|jogadores|motd]": "Consulta a API pública da Uma Simples Casa.",
        "SOS": "Executa o diagnóstico local.",
        "uimode": "Alterna as cores ANSI do terminal.",
        "update_check": "Verifica e instala atualizações da C_A OS e do Pixlet-Go.",
        ".lunar.client.files": "Lista os ficheiros locais da área Lunar.",
        ".minecraft.files": "Lista os ficheiros locais da área Minecraft.",
        "implode false": "Cria um backup local.",
        "implode true": "Envia um backup para o Firestore.",
        "cloud.login <email>": "Inicia sessão no Firebase.",
        "cloud.register <email>": "Cria uma conta Firebase.",
        "cloud.logout": "Termina a sessão Firebase.",
        "cloud.refresh": "Restaura o snapshot do Firestore.",
    }
    COMMANDS = tuple(COMMAND_DESCRIPTIONS)
    # "language" is safe: it only reads or writes the signed-in
    # user's own language preference (users/{uid}/settings/
    # preferences), never runs anything, never touches another
    # account and never gates anything admin-only — like
    # "lock timeout", a harmless user preference. It stays
    # available in safety mode. "perfil" is safe for the same
    # reason: it only reads or writes the signed-in user's own
    # profile (users/{uid}/profile/main) and @nick claim. "ppt"
    # is safe too: one local
    # round against the computer, no writes, no network.
    SAFE_COMMANDS = {"help", "logout", "off", "osaccess", "sos", "wiki", "lock", "language", "perfil", "ppt"}

    # Premium-only commands. They are NOT in COMMAND_DESCRIPTIONS
    # on purpose: a free or Starter user never sees them in help,
    # in completions or in suggestions, and the engine refuses them
    # with a short message saying the game is premium-only. The
    # tier check is the session tier (see admin.compute_premium_tier).
    PREMIUM_COMMAND_DESCRIPTIONS = {
        "ppt <pedra|papel|tesoura>": "Pedra-papel-tesoura contra o computador, com placar da sessão (só Premium e Premium Plus).",
    }

    # Admin-only commands. They are NOT in COMMAND_DESCRIPTIONS on
    # purpose: a non-admin never sees them in help, in completions or
    # in suggestions, and the engine refuses them outright. The admin
    # check is the signed-in Firebase UID (see admin.py); the real
    # enforcement is the Firestore rules.
    ADMIN_COMMAND_DESCRIPTIONS = {
        "admin": "Terminal de administração (só o admin).",
        "admin help": "Mostra os comandos de administração.",
        "admin status": "Mostra a conta, o dispositivo e o premium.",
        "admin premium grant <uid|@nick> <nível>": "Atribui premium (starter, premium ou plus) a uma conta.",
        "admin premium revoke <uid|@nick>": "Remove o premium de uma conta.",
        "admin premium show <uid|@nick>": "Mostra o premium de uma conta.",
        "admin reports": "Lista os reports da wiki (os mais recentes primeiro).",
        "admin accesslog <uid|@nick>": "Lista os inícios de sessão de uma conta (os mais recentes primeiro).",
        "admin warnings": "Lista os avisos de hack (os mais recentes primeiro).",
        "admin punish <uid|@nick> <warn|suspend|ban> <motivo>": "Pune uma conta: aviso, suspensão ou banimento.",
        "admin unpunish <uid|@nick>": "Levanta a punição de uma conta.",
        "admin punishments [uid|@nick]": "Lista as punições (todas, ou de uma conta).",
        "accesslog": "Lista os inícios de sessão falhados neste computador (só o admin).",
    }
    ADMIN_HELP_TEXT = (
        "Terminal de administração — só para o admin:\n"
        "  admin — mostra o estado (conta, dispositivo, premium)\n"
        "  admin help — mostra esta lista\n"
        "  admin status — mostra a conta, o dispositivo e o premium\n"
        "  admin premium grant <uid|@nick> <starter|premium|plus> — atribui premium a uma conta\n"
        "  admin premium revoke <uid|@nick> — remove o premium de uma conta\n"
        "  admin premium show <uid|@nick> — mostra o premium de uma conta\n"
        "  admin reports — lista os reports da wiki\n"
        "  admin accesslog <uid|@nick> — lista os inícios de sessão de uma conta\n"
        "  admin warnings — lista os avisos de hack\n"
        "  admin punish <uid|@nick> <warn|suspend|ban> <motivo> — pune uma conta\n"
        "  admin unpunish <uid|@nick> — levanta a punição de uma conta\n"
        "  admin punishments [uid|@nick] — lista as punições\n"
        "  accesslog — lista os inícios de sessão falhados neste computador"
    )

    def _descriptions(self) -> dict:
        """All commands this session may see (admin ones only for
        the admin, premium ones only for Premium and Plus)."""
        descriptions = dict(self.COMMAND_DESCRIPTIONS)
        if self._admin():
            descriptions.update(self.ADMIN_COMMAND_DESCRIPTIONS)
        if self._premium():
            descriptions.update(self.PREMIUM_COMMAND_DESCRIPTIONS)
        return descriptions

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
        command_key = command.casefold()
        arguments = parts[1:]
        if safe_mode and command_key not in self.SAFE_COMMANDS:
            return CommandResult("Modo de segurança ativo: esse comando está bloqueado.")

        if command_key == "help":
            if len(arguments) > 2:
                return CommandResult("Uso: help [comando]")
            descriptions = self._descriptions()
            requested = " ".join(arguments).casefold()
            if requested:
                matching = next(
                    (
                        (syntax, value)
                        for syntax, value in descriptions.items()
                        if syntax.casefold() == requested
                        or syntax.split(" ", 1)[0].casefold() == requested
                        or any(
                            alias.strip().casefold() == requested
                            for alias in syntax.split("|")
                        )
                    ),
                    None,
                )
                if matching is None:
                    return CommandResult(
                        "Comando desconhecido: " + requested + ". Escreve help."
                    )
                syntax, description = matching
                return CommandResult(syntax + " — " + description)
            lines = ["Comandos disponíveis:"]
            lines.extend(
                "  " + syntax + " — " + description
                for syntax, description in descriptions.items()
            )
            return CommandResult("\n".join(lines))
        if command_key == "wiki":
            if len(arguments) > 1:
                return CommandResult(
                    format_error(
                        ERROR_WIKI_PAGE_NOT_FOUND,
                        "Uso: wiki [ID]",
                    )
                )
            if arguments and arguments[0].casefold() == "update":
                # Refreshing downloads from the site, so it is blocked
                # in safety mode like every other network query.
                if safe_mode:
                    return CommandResult(
                        "Modo de segurança ativo: a atualização da wiki está bloqueada."
                    )
                if self._wiki_refresh is None:
                    return CommandResult(
                        "A atualização da wiki não está disponível nesta sessão. "
                        "A wiki guardada continua disponível com: wiki"
                    )
                try:
                    ok, _count, message = self._wiki_refresh()
                except Exception:
                    return CommandResult(
                        "Não foi possível atualizar a wiki. "
                        "A mostrar a versão guardada."
                    )
                if ok:
                    return CommandResult(message)
                return CommandResult(
                    "Não foi possível atualizar a wiki: " + message + " "
                    "A mostrar a versão guardada."
                )
            return CommandResult(
                render_wiki(
                    arguments[0] if arguments else None,
                    pages=self._active_wiki_pages(),
                )
            )
        if command_key == "history":
            if len(arguments) > 1:
                return CommandResult("Uso: history [1-100]")
            if arguments:
                try:
                    limit = int(arguments[0])
                except ValueError:
                    return CommandResult("Uso: history [1-100]")
                if not 1 <= limit <= 100:
                    return CommandResult("Uso: history [1-100]")
            else:
                limit = 20
            return CommandResult("A consultar o histórico...", action="history:" + str(limit))
        if command_key == "accesslog":
            # Admin-only: failed sign-ins on a shared computer can
            # name other users' accounts, so only the admin sees them.
            if not self._admin():
                return CommandResult(
                    "Este comando é só para o administrador do C_A OS."
                )
            if arguments:
                return CommandResult("Uso: accesslog")
            return CommandResult(
                "A carregar os inícios de sessão falhados...", action="accesslog"
            )
        if command_key in {"clear", "cls"}:
            if arguments:
                return CommandResult("Uso: clear | cls")
            return CommandResult("", action="clear_terminal")
        if command_key == "logout":
            return CommandResult("Sessão encerrada.", action="logout")
        if command_key == "lock":
            if not arguments:
                return CommandResult("A bloquear a sessão...", action="lock")
            if arguments[0].casefold() != "timeout" or len(arguments) > 2:
                return CommandResult("Uso: lock | lock timeout [minutos]")
            if len(arguments) == 1:
                return CommandResult(
                    "A consultar o tempo de bloqueio...", action="lock:timeout"
                )
            try:
                minutes = int(arguments[1])
            except ValueError:
                return CommandResult("Uso: lock timeout <minutos> (0 a 480; 0 desativa).")
            if not 0 <= minutes <= 480:
                return CommandResult("Uso: lock timeout <minutos> (0 a 480; 0 desativa).")
            return CommandResult(
                "A guardar o tempo de bloqueio...",
                action="lock:timeout:" + str(minutes),
            )
        if command_key == "language":
            if len(arguments) > 1:
                return CommandResult(self._t("language_usage"))
            if not arguments:
                return CommandResult(
                    self._t("language_loading"), action="language"
                )
            code = arguments[0].casefold()
            if code not in SUPPORTED_LANGUAGES:
                return CommandResult(
                    self._t("language_invalid")
                    + " "
                    + self._t("language_usage")
                )
            return CommandResult(
                self._t("language_saving"),
                action="language:set:" + code,
            )
        if command_key == "perfil":
            # The profile (users/{uid}/profile/main): show it, or
            # set one field. The engine only parses and validates
            # the shape (name 1-30, bio up to 200, color one of the
            # fixed palette keys, nick in the registry format); the
            # TerminalApp writes it and gates the color on the
            # Premium tier. The action carries the value after the
            # last colon, like chat messages do.
            if not arguments:
                return CommandResult(
                    "A carregar o perfil...", action="perfil:show"
                )
            subcommand = arguments[0].casefold()
            if subcommand == "nome":
                name = " ".join(arguments[1:]).strip()
                if not (
                    PROFILE_DISPLAY_NAME_MIN
                    <= len(name)
                    <= PROFILE_DISPLAY_NAME_MAX
                ):
                    return CommandResult(self._t("perfil_invalid_name"))
                return CommandResult(
                    "A guardar o perfil...",
                    action="perfil:set:name:" + name,
                )
            if subcommand == "bio":
                bio = " ".join(arguments[1:]).strip()
                if len(bio) > PROFILE_BIO_MAX:
                    return CommandResult(self._t("perfil_invalid_bio"))
                return CommandResult(
                    "A guardar o perfil...",
                    action="perfil:set:bio:" + bio,
                )
            if subcommand == "cor":
                if len(arguments) != 2:
                    return CommandResult(self._t("perfil_usage"))
                key = arguments[1].casefold()
                if not is_valid_accent_key(key):
                    return CommandResult(
                        self._t(
                            "perfil_invalid_color",
                            colors=", ".join(PALETTE),
                        )
                    )
                return CommandResult(
                    "A guardar o perfil...",
                    action="perfil:set:color:" + key,
                )
            if subcommand == "minecraft":
                if len(arguments) != 2:
                    return CommandResult(self._t("perfil_usage"))
                # '-' clears the name (back to the colored
                # initial); anything else must be a Minecraft
                # name. It is only a claim — never proof.
                minecraft_name = (
                    "" if arguments[1] == "-" else arguments[1]
                )
                if not minecraft_name and arguments[1] != "-":
                    return CommandResult(
                        self._t("perfil_invalid_minecraft")
                    )
                if minecraft_name and not is_valid_minecraft_name(
                    minecraft_name
                ):
                    return CommandResult(
                        self._t("perfil_invalid_minecraft")
                    )
                return CommandResult(
                    "A guardar o perfil...",
                    action="perfil:set:minecraft:" + minecraft_name,
                )
            if subcommand == "nick":
                if len(arguments) != 2:
                    return CommandResult(self._t("perfil_usage"))
                nick = arguments[1].lstrip("@").lower()
                if not is_valid_nick(nick):
                    return CommandResult(self._t("perfil_invalid_nick"))
                return CommandResult(
                    "A guardar o @nick...",
                    action="perfil:set:nick:" + nick,
                )
            return CommandResult(self._t("perfil_usage"))
        if command_key == "ppt":
            # Pedra-papel-tesoura against the computer, Premium and
            # Plus only. A free or Starter user gets a short message
            # saying it is premium-only and how to earn Premium —
            # never the game itself, and never a mention in help.
            if not self._premium():
                return CommandResult(self._t("ppt_needs_premium"))
            if not arguments:
                return CommandResult(
                    self._t("ppt_usage"), action="ppt:score"
                )
            choice = arguments[0].casefold()
            if choice not in PPT_CHOICES or len(arguments) != 1:
                return CommandResult(self._t("ppt_usage"))
            return CommandResult(
                "A jogar...", action="ppt:play:" + choice
            )
        if command_key == "off":
            return CommandResult("C_A OS foi desligado.", action="shutdown")
        if command_key == "osaccess":
            if not arguments:
                label = "ativo" if safe_mode else "desativado"
                return CommandResult("Modo de segurança " + label + ".")
            if len(arguments) != 1 or arguments[0].casefold() not in {
                "normal",
                "safety-mode",
            }:
                return CommandResult("Uso: osaccess [normal|safety-mode]")
            enabled = arguments[0].casefold() == "safety-mode"
            label = "ativado" if enabled else "desativado"
            return CommandResult(
                "Modo de segurança " + label + ".", safe_mode=enabled
            )
        if command_key == "browse":
            if len(arguments) != 1:
                return CommandResult("Uso: browse https://endereco.example")
            parsed = urlparse(arguments[0])
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                return CommandResult("Por segurança, browse aceita somente URLs http:// ou https://.")
            return CommandResult("Abrindo no navegador padrão: " + arguments[0], action="browse:" + arguments[0])
        if command_key == "appstore":
            if not arguments or (
                len(arguments) == 1 and arguments[0].casefold() == "list"
            ):
                return CommandResult(
                    "A consultar as aplicações publicadas...", action="appstore:list"
                )
            if len(arguments) == 1 and arguments[0].casefold() == "installed":
                return CommandResult(
                    "Aplicações instaladas:", action="appstore:installed"
                )
            if (
                len(arguments) == 2
                and arguments[0].casefold() == "install"
                and is_valid_app_id(arguments[1].casefold())
            ):
                return CommandResult(
                    "A preparar a instalação...",
                    action="appstore:install:" + arguments[1].casefold(),
                )
            if (
                len(arguments) == 2
                and arguments[0].casefold() == "uninstall"
                and is_valid_app_id(arguments[1].casefold())
            ):
                return CommandResult(
                    "A preparar a desinstalação...",
                    action="appstore:uninstall:" + arguments[1].casefold(),
                )
            return CommandResult(
                "Uso: appstore [list|installed|install <id>|uninstall <id>]. "
                "Use appstore list para ver os IDs disponíveis."
            )
        if command_key == "pixlet-go":
            if len(arguments) > 1 or (arguments and arguments[0].casefold() != "update"):
                return CommandResult("Uso: pixlet-go [update]")
            action = "pixlet_go:update" if arguments else "pixlet_go:launch"
            message = (
                "A verificar atualizações do Pixlet-Go..."
                if arguments
                else "A preparar o browser Pixlet-Go..."
            )
            return CommandResult(message, action=action)
        if command_key == "files":
            return CommandResult("Arquivos locais do C_A OS:", action="files")
        if command_key == "search":
            query = " ".join(arguments).strip()
            if not query or len(query) > 256:
                return CommandResult("Uso: search <texto> (máximo de 256 caracteres)")
            return CommandResult(
                "A procurar na workspace...", action="search:" + query
            )
        if command_key == "bbeditor":
            return CommandResult("Abrindo o editor local...", action="editor")
        if command_key == "load":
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
        if command_key == "multiplayer":
            # Multiplayer is a network game (Realtime Database), so
            # it stays blocked in safety mode like every other
            # network query and like the local games.
            if not arguments:
                return CommandResult(
                    self._t("multiplayer_help"), action="multiplayer:help"
                )
            subcommand = arguments[0].casefold()
            if subcommand == "host":
                if len(arguments) != 1:
                    return CommandResult(self._t("multiplayer_usage"))
                return CommandResult(
                    "A criar a sessão multijogador...",
                    action="multiplayer:host",
                )
            if subcommand == "open":
                if len(arguments) != 1:
                    return CommandResult(self._t("multiplayer_usage"))
                return CommandResult(
                    "A listar as sessões abertas...",
                    action="multiplayer:open",
                )
            if subcommand in {"join", "board", "leave"}:
                if len(arguments) != 2:
                    return CommandResult(self._t("multiplayer_usage"))
                code = arguments[1]
                if not is_valid_session_code(code):
                    return CommandResult(self._t("multiplayer_usage"))
                return CommandResult(
                    "A abrir a sessão multijogador...",
                    action="multiplayer:" + subcommand + ":" + code,
                )
            if subcommand == "play":
                if len(arguments) != 3:
                    return CommandResult(self._t("multiplayer_usage"))
                code = arguments[1]
                try:
                    cell = int(arguments[2])
                except ValueError:
                    return CommandResult(self._t("multiplayer_usage"))
                if not is_valid_session_code(code) or not 1 <= cell <= 9:
                    return CommandResult(self._t("multiplayer_usage"))
                return CommandResult(
                    "A jogar...",
                    action="multiplayer:play:" + code + ":" + str(cell),
                )
            return CommandResult(self._t("multiplayer_usage"))
        if command_key == "friends":
            # Friends are network writes/reads (Firestore), so the
            # whole command stays blocked in safety mode like every
            # other cloud command.
            if not arguments:
                return CommandResult(
                    "A carregar os amigos...", action="friends:list"
                )
            subcommand = arguments[0].casefold()
            if subcommand == "requests":
                if len(arguments) != 1:
                    return CommandResult(self._t("friends_usage"))
                return CommandResult(
                    "A carregar os pedidos de amizade...",
                    action="friends:requests",
                )
            if subcommand in {"add", "accept", "decline", "remove"}:
                if len(arguments) != 2:
                    return CommandResult(self._t("friends_usage"))
                uid = arguments[1]
                if not is_valid_uid_or_nick(uid):
                    return CommandResult(self._t("friends_invalid_uid"))
                return CommandResult(
                    "A gerir o pedido de amizade...",
                    action="friends:" + subcommand + ":" + uid,
                )
            return CommandResult(self._t("friends_usage"))
        if command_key == "chat":
            # Chat is network reads/writes (Realtime Database), so
            # the whole command stays blocked in safety mode like
            # every other cloud command. The action carries the
            # message after the last colon (split with maxsplit in
            # cli.py), so colons inside a message are safe.
            if not arguments:
                return CommandResult(self._t("chat_usage"))
            if arguments[0].casefold() == GENERAL_CHANNEL:
                if len(arguments) == 1:
                    return CommandResult(
                        "A carregar o canal geral...",
                        action="chat:read:general",
                    )
                text = " ".join(arguments[1:]).strip()
                if not text or len(text) > MAX_MESSAGE_LENGTH:
                    return CommandResult(self._t("chat_invalid_message"))
                return CommandResult(
                    "A enviar a mensagem...",
                    action="chat:send:general:" + text,
                )
            uid = arguments[0]
            if not is_valid_uid_or_nick(uid):
                return CommandResult(self._t("friends_invalid_uid"))
            if len(arguments) == 1:
                return CommandResult(
                    "A carregar a conversa...",
                    action="chat:read:dm:" + uid,
                )
            text = " ".join(arguments[1:]).strip()
            if not text or len(text) > MAX_MESSAGE_LENGTH:
                return CommandResult(self._t("chat_invalid_message"))
            return CommandResult(
                "A enviar a mensagem...",
                action="chat:send:dm:" + uid + ":" + text,
            )
        if command_key == "paixel":
            question = " ".join(arguments).strip()
            if len(question) > 2000:
                return CommandResult("A pergunta para a PAixel não pode exceder 2000 caracteres.")
            return CommandResult(
                "A perguntar à PAixel (sem conta)...",
                action="paixel:" + question,
            )
        if command_key == "uscinfo":
            if len(arguments) > 1:
                return CommandResult("Uso: USCinfo [estado|jogadores|motd]")
            topic = arguments[0].casefold() if arguments else "todos"
            if topic not in {"todos", "estado", "jogadores", "motd"}:
                return CommandResult("Uso: USCinfo [estado|jogadores|motd]")
            return CommandResult(
                "A consultar a API pública USCinfo...",
                action="uscinfo:" + topic,
            )
        if command_key == "sos":
            return CommandResult(
                "Diagnóstico local concluído. Para uma emergência real, contate os serviços locais."
            )
        if command_key == "uimode":
            return CommandResult("Alternando modo de interface...", action="toggle_ui")
        if command_key == "update_check":
            return CommandResult(
                "A verificar atualizações no GitHub...",
                action="update_check",
            )
        if command_key in {".lunar.client.files", ".minecraft.files"}:
            area = "lunar" if command_key.startswith(".lunar") else "minecraft"
            return CommandResult("Conteúdo local de " + area + ":", action="list:" + area)
        if command_key == "implode":
            if len(arguments) != 1 or arguments[0].lower() not in {"true", "false"}:
                return CommandResult("Uso: implode true|false")
            if arguments[0].lower() == "true":
                return CommandResult("Enviando backup para o Firestore...", action="cloud_backup")
            return CommandResult("Criando backup local...", action="backup")
        if command_key in {"cloud.login", "cloud.register"}:
            if len(arguments) != 1 or "@" not in arguments[0]:
                return CommandResult("Uso: " + command_key + " email@example.com")
            action = "cloud_register" if command_key == "cloud.register" else "cloud_login"
            return CommandResult("Autenticando no Firebase...", action=action + ":" + arguments[0])
        if command_key == "cloud.logout":
            return CommandResult("Sessão Firebase encerrada.", action="cloud_logout")
        if command_key == "cloud.refresh":
            return CommandResult("Buscando snapshot no Firestore...", action="cloud_restore")
        if command_key == "admin":
            # Admin commands are blocked in safety mode by the check
            # at the top of execute ("admin" is not a safe command),
            # and refused here for anyone but the admin UID.
            if not self._admin():
                return CommandResult(
                    "Este comando é só para o administrador do C_A OS."
                )
            if not arguments:
                return CommandResult(
                    "A consultar o estado de admin...", action="admin:status"
                )
            subcommand = arguments[0].casefold()
            if subcommand == "help":
                if len(arguments) != 1:
                    return CommandResult("Uso: admin help")
                return CommandResult(self.ADMIN_HELP_TEXT)
            if subcommand == "status":
                if len(arguments) != 1:
                    return CommandResult("Uso: admin status")
                return CommandResult(
                    "A consultar o estado de admin...", action="admin:status"
                )
            if subcommand == "reports":
                if len(arguments) != 1:
                    return CommandResult("Uso: admin reports")
                return CommandResult(
                    "A carregar os reports da wiki...", action="admin:reports"
                )
            if subcommand == "accesslog":
                if len(arguments) != 2:
                    return CommandResult("Uso: admin accesslog <uid|@nick>")
                uid = arguments[1]
                if not is_valid_uid_or_nick(uid):
                    return CommandResult(
                        "Usa o @nick da pessoa (ex.: @maria) ou o UID Firebase da conta."
                    )
                return CommandResult(
                    "A carregar o registo de acessos...",
                    action="admin:accesslog:" + uid,
                )
            if subcommand == "warnings":
                if len(arguments) != 1:
                    return CommandResult("Uso: admin warnings")
                return CommandResult(
                    "A carregar os avisos de hack...", action="admin:warnings"
                )
            if subcommand == "punish":
                if len(arguments) < 4:
                    return CommandResult(
                        "Uso: admin punish <uid|@nick> <warn|suspend|ban> <motivo>"
                    )
                uid, punishment_type = arguments[1], arguments[2].casefold()
                reason = " ".join(arguments[3:])
                if not is_valid_uid_or_nick(uid):
                    return CommandResult(
                        "Usa o @nick da pessoa (ex.: @maria) ou o UID Firebase da conta."
                    )
                if punishment_type not in PUNISHMENT_TYPES:
                    return CommandResult(
                        "Tipo inválido. Usa warn, suspend ou ban."
                    )
                if not is_valid_punishment_reason(reason):
                    return CommandResult(
                        "O motivo precisa de 3 a 500 caracteres."
                    )
                return CommandResult(
                    "A punir a conta...",
                    action="admin:punish:"
                    + uid + ":" + punishment_type + ":" + reason,
                )
            if subcommand == "unpunish":
                if len(arguments) != 2:
                    return CommandResult("Uso: admin unpunish <uid|@nick>")
                uid = arguments[1]
                if not is_valid_uid_or_nick(uid):
                    return CommandResult(
                        "Usa o @nick da pessoa (ex.: @maria) ou o UID Firebase da conta."
                    )
                return CommandResult(
                    "A levantar a punição...", action="admin:unpunish:" + uid
                )
            if subcommand == "punishments":
                if len(arguments) > 2:
                    return CommandResult("Uso: admin punishments [uid|@nick]")
                if len(arguments) == 2:
                    uid = arguments[1]
                    if not is_valid_uid_or_nick(uid):
                        return CommandResult(
                            "Usa o @nick da pessoa (ex.: @maria) ou o UID Firebase da conta."
                        )
                    return CommandResult(
                        "A carregar as punições...",
                        action="admin:punishments:" + uid,
                    )
                return CommandResult(
                    "A carregar as punições...", action="admin:punishments"
                )
            if subcommand == "premium":
                if len(arguments) < 2:
                    return CommandResult(
                        "Uso: admin premium <grant|revoke|show> <uid|@nick> [nível]"
                    )
                premium_action = arguments[1].casefold()
                if premium_action == "grant":
                    if len(arguments) != 4:
                        return CommandResult(
                            "Uso: admin premium grant <uid|@nick> <starter|premium|plus>"
                        )
                    uid, level = arguments[2], arguments[3].casefold()
                    if not is_valid_uid_or_nick(uid):
                        return CommandResult(
                            "Usa o @nick da pessoa (ex.: @maria) ou o UID Firebase da conta."
                        )
                    if level not in PREMIUM_LEVELS:
                        return CommandResult(
                            "Nível inválido. Usa starter, premium ou plus."
                        )
                    return CommandResult(
                        "A atribuir premium...",
                        action="admin:premium:grant:" + uid + ":" + level,
                    )
                if premium_action in {"revoke", "show"}:
                    if len(arguments) != 3:
                        return CommandResult(
                            "Uso: admin premium " + premium_action + " <uid|@nick>"
                        )
                    uid = arguments[2]
                    if not is_valid_uid_or_nick(uid):
                        return CommandResult(
                            "Usa o @nick da pessoa (ex.: @maria) ou o UID Firebase da conta."
                        )
                    return CommandResult(
                        "A consultar o premium...",
                        action="admin:premium:" + premium_action + ":" + uid,
                    )
                return CommandResult(
                    "Uso: admin premium <grant|revoke|show> <uid|@nick> [nível]"
                )
            return CommandResult(
                "Subcomando admin desconhecido. Escreve admin help."
            )
        command_names = {
            part.strip().split()[0].casefold()
            for syntax in self._descriptions()
            for part in syntax.split("|")
            if part.strip()
        }
        suggestion = difflib.get_close_matches(command_key, command_names, n=1, cutoff=0.65)
        if suggestion:
            return CommandResult(
                "Comando desconhecido. Quiseste dizer "
                + suggestion[0]
                + "? Escreve help para ver a lista disponível."
            )
        return CommandResult("Comando desconhecido. Digite help para ver a lista disponível.")