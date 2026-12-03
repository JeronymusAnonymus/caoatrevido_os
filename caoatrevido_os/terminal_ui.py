"""Full-screen text interface for a real terminal emulator window."""

import random
import textwrap
import unicodedata
from pathlib import Path
from typing import Any, List, Optional, Tuple

try:
    import curses
except ImportError:
    curses = None

from .cli import TerminalApp
from .firebase_client import FirebaseError
from .games import GAME_CATALOG, GameState, start_game, submit_game_answer


class CursesTerminal:
    def __init__(self, project_root: Optional[Path] = None) -> None:
        self.project_root = (
            Path(project_root).resolve()
            if project_root is not None
            else Path(__file__).resolve().parents[1]
        )
        self.backend = TerminalApp(
            project_root=self.project_root,
            input_fn=self._read_prompt,
            password_fn=self._read_password,
            output_fn=self._append_output,
            ui_action_fn=self._handle_ui_action,
        )
        self.screen: Any = None
        self.output_lines: List[Tuple[str, str]] = []
        self.username = ""
        self.cursor_y = 0
        self.light_mode = False
        self.should_exit = False
        self.logout_requested = False
        self.view = "desktop"
        self.selected_index = 0
        self.active_game: Optional[GameState] = None
        self.game_message = ""
        self.file_folder = self.backend.workspace_path
        self.command_history: List[str] = []
        self.history_cursor = 0
        self.rng = random.Random()
        self.login_stage = "keys"

    def run(self) -> None:
        if curses is None:
            raise RuntimeError("A interface curses não está disponível neste sistema.")
        curses.wrapper(self._main)

    def _main(self, screen: Any) -> None:
        self.screen = screen
        screen.keypad(True)
        try:
            curses.curs_set(1)
        except curses.error:
            pass
        self._setup_colors()
        self._append_output("C_A OS 0.1 | C_A Studios", "system")
        self._append_output("Terminal local. Digite help para ver os comandos.", "system")
        try:
            while not self.should_exit:
                user_id = self._login()
                if user_id is None:
                    break
                self.backend.current_user_id = user_id
                self.backend.safe_mode = False
                if not self._session(user_id):
                    break
                self.backend.current_user_id = ""
        except (KeyboardInterrupt, EOFError):
            self.should_exit = True

    def _setup_colors(self) -> None:
        if not curses.has_colors():
            return
        try:
            curses.start_color()
            curses.use_default_colors()
            curses.init_pair(1, curses.COLOR_GREEN, -1)
            curses.init_pair(2, curses.COLOR_CYAN, -1)
            curses.init_pair(3, curses.COLOR_RED, -1)
            curses.init_pair(4, curses.COLOR_YELLOW, -1)
        except curses.error:
            pass

    def _login(self) -> Optional[str]:
        if self.backend.firebase_error:
            self.login_stage = "credentials"
            self._draw_login(self.backend.firebase_error)
            self._wait_for_key()
            return None
        while True:
            self.login_stage = "credentials"
            self._draw_login("")
            self.cursor_y = max(8, self.screen.getmaxyx()[0] // 2 - 4)
            mode = self._read_field("1 Entrar  /  2 Criar conta: ", max_length=1)
            if mode is None:
                return None
            mode = mode or "1"
            if mode not in {"1", "2"}:
                self._draw_login("Escolhe 1 para entrar ou 2 para criar uma conta.")
                self._wait_for_key()
                continue
            email = self._read_field("Email Firebase: ", max_length=254)
            if email is None:
                return None
            password = self._read_field("Palavra-passe Firebase: ", hidden=True, max_length=256)
            if password is None:
                return None
            if mode == "2":
                confirmation = self._read_field(
                    "Confirmar palavra-passe: ", hidden=True, max_length=256
                )
                if confirmation is None:
                    return None
                if password != confirmation:
                    self._draw_login("As palavras-passe não coincidem.")
                    self._wait_for_key()
                    continue
                try:
                    user_id = self.backend.authenticate_firebase(email, password, register=True)
                    self.backend._activate_if_needed()
                except (FirebaseError, ValueError) as error:
                    self.backend.firebase_logout()
                    self._draw_login(str(error))
                    self._wait_for_key()
                    continue
                self.username = self.backend.current_user_email
                self._append_output("Conta Firebase criada para " + self.username + ".", "system")
                return user_id
            try:
                user_id = self.backend.authenticate_firebase(email, password)
                self.backend._activate_if_needed()
            except (FirebaseError, ValueError) as error:
                self.backend.firebase_logout()
                self._draw_login(str(error))
                self._wait_for_key()
                continue
            self.username = self.backend.current_user_email
            self._append_output("Sessão Firebase iniciada para " + self.username + ".", "system")
            return user_id

    def _session(self, username: str) -> bool:
        self.view = "desktop"
        self.selected_index = 0
        self.active_game = None
        self.logout_requested = False
        history = self.backend.store.get_history(username, limit=100)
        self.command_history = [entry[0] for entry in history]
        self.history_cursor = len(self.command_history)
        self._append_output("Sessão local iniciada. Use off para sair.", "system")
        for command, output in history[-8:]:
            self._append_output("C_A> " + command, "command")
            self._append_output(output, "output")

        while True:
            command = self._read_command(self.username or username)
            if command is None:
                if self.logout_requested:
                    self.backend.firebase_logout()
                    self.username = ""
                    self._append_output("Sessão local terminada.", "system")
                    return True
                continue
            if self.active_game is not None and command.strip().lower() not in {"off", "logout"}:
                self._handle_game_input(command)
                continue
            if not command.strip():
                continue
            self._execute_command(username, command)
            if self.should_exit:
                return False
            if self.logout_requested:
                self.backend.firebase_logout()
                self.username = ""
                return True

    def _execute_command(self, username: str, command: str) -> None:
        self._append_output("C_A:" + (self.username or username) + "> " + command, "command")
        result = self.backend.engine.execute(command, safe_mode=self.backend.safe_mode)
        if result.output:
            self._append_output(result.output, "output")
        if result.safe_mode is not None:
            self.backend.safe_mode = result.safe_mode
        history_command = (
            "winaccess [comando Windows]"
            if (result.action or "").startswith("windows_command:")
            else command
        )
        self.backend.store.add_history(username, history_command, result.output)
        self.command_history.append(command)
        self.history_cursor = len(self.command_history)

        action = result.action or ""
        if action == "logout":
            self.logout_requested = True
            return
        if action == "game_menu":
            self.view = "games"
            self.selected_index = 0
            return
        if action.startswith("load_game:"):
            self._start_game(action.split(":", 1)[1])
            return
        if action == "toggle_ui":
            self.light_mode = not self.light_mode
        if action not in {"shutdown"}:
            self.view = "shell"
        if not self.backend.perform_action(result, username):
            self.backend.firebase_logout()
            self.should_exit = True

    def _handle_ui_action(self, action: str) -> None:
        if action == "start_os":
            self.view = "desktop"
            self.selected_index = 0
        elif action == "clear_terminal":
            self.output_lines.clear()
            if self.username and self.screen is not None:
                self._draw_terminal()

    def _items_for_view(self) -> List[Tuple[str, str, str]]:
        if self.view == "desktop":
            return [
                ("Terminal", "Abrir a linha de comandos.", "view:shell"),
                ("Aplicações", "Editor de notas e ferramentas locais.", "view:applications"),
                ("Jogos", "Abrir o catálogo e carregar um jogo.", "view:games"),
                ("Ficheiros", "Explorar data/workspace.", "view:files"),
                ("Definições", "Modo de segurança e paleta.", "view:settings"),
                ("Terminar sessão", "Voltar ao login local.", "logout"),
            ]
        if self.view == "applications":
            return [
                ("bbEditor", "Editar a nota local.", "command:bbEditor"),
                ("Browser", "Abre um endereço com browse https://...", "view:shell"),
                ("Ficheiros", "Ver a área de trabalho local.", "view:files"),
                ("Voltar", "Regressar ao menu principal.", "view:desktop"),
            ]
        if self.view == "games":
            games = [
                (game.title, game.description, "load:" + game.slug)
                for game in GAME_CATALOG
            ]
            games.append(("Voltar", "Regressar ao menu principal.", "view:desktop"))
            return games
        if self.view == "files":
            self.file_folder.mkdir(parents=True, exist_ok=True)
            entries = sorted(
                self.file_folder.iterdir(),
                key=lambda item: (item.is_file(), item.name.lower()),
            )
            items = [
                (
                    ("[DIR] " if entry.is_dir() else "      ") + entry.name,
                    "Abrir pasta" if entry.is_dir() else "Pré-visualizar texto",
                    "file:" + str(index),
                )
                for index, entry in enumerate(entries[:50])
            ]
            items.append(("Voltar", "Subir uma pasta ou regressar ao menu principal.", "file-back"))
            if not entries:
                items.insert(0, ("(pasta vazia)", "Sem ficheiros nesta pasta.", "noop"))
            return items
        if self.view == "settings":
            safe_state = "ATIVADO" if self.backend.safe_mode else "desativado"
            return [
                ("Modo de segurança: " + safe_state, "Bloqueia comandos operacionais.", "toggle:safe"),
                ("Alto contraste: " + ("ativo" if self.light_mode else "inativo"), "Aumenta o contraste do texto.", "toggle:palette"),
                ("Voltar", "Regressar ao menu principal.", "view:desktop"),
            ]
        return []

    def _open_file_selection(self, index: int) -> None:
        entries = sorted(
            self.file_folder.iterdir(),
            key=lambda item: (item.is_file(), item.name.lower()),
        )
        if index >= len(entries):
            return
        path = entries[index].resolve()
        workspace = self.backend.workspace_path.resolve()
        if path != workspace and workspace not in path.parents:
            self._append_output("Acesso fora da área de trabalho bloqueado.", "error")
            return
        if path.is_dir():
            self.file_folder = path
            self.selected_index = 0
            return
        try:
            content = path.read_text(encoding="utf-8")[:8000]
        except (OSError, UnicodeError):
            self._append_output("Este ficheiro não pode ser pré-visualizado como texto.", "error")
            return
        self.view = "shell"
        self._append_output("Pré-visualização: " + path.name, "system")
        self._append_output(content, "output")

    def _draw_login(self, error: str) -> None:
        self.screen.erase()
        height, width = self.screen.getmaxyx()
        self._draw_header("C_A OS  /  FIREBASE AUTH")
        title = "INICIAR SESSAO CLOUD"
        description = "1 entra  /  2 cria conta  |  password managed by Firebase"
        self._draw_center(max(3, height // 2 - 6), "C_A OS", 1, bold=True)
        self._draw_center(max(5, height // 2 - 4), title, 2)
        self._draw_center(max(6, height // 2 - 3), description, 0)
        if width >= 50:
            self._draw_center(max(7, height // 2 - 2), "-" * min(48, width - 8), 0)
        if error:
            self._draw_center(min(height - 3, height // 2 + 5), error, 3)
        self._draw_footer("A palavra-passe nunca fica local  |  Esc cancela  |  Ctrl+C sai")
        self.screen.refresh()

    def _draw_header(self, status: str) -> None:
        height, width = self.screen.getmaxyx()
        self._safe_addstr(0, 2, "C_A  /  STUDIOS", width - 4, 1, True)
        self._safe_addstr(1, 2, status, width - 4, 2)
        if height > 2:
            self._safe_addstr(2, 0, "-" * max(0, width - 1), width - 1, 0)

    def _draw_terminal(self, prompt_text: str = "", input_text: str = "", hidden: bool = False) -> None:
        self.screen.erase()
        height, width = self.screen.getmaxyx()
        mode = "SAFETY MODE" if self.backend.safe_mode else "NORMAL MODE"
        if self.light_mode:
            mode += "  /  HIGH CONTRAST"
        self._draw_header("SESSION: " + self.username.upper() + "  /  " + mode)

        if self.active_game is not None:
            self._draw_game_view(height)
        elif self.view == "shell":
            self._draw_shell_output(width, height)
        else:
            self._draw_menu_view(width, height)

        if height >= 3:
            self._safe_addstr(height - 3, 0, "-" * max(0, width - 1), width - 1, 0)
            prompt = prompt_text + ("*" * len(input_text) if hidden else input_text)
            self._safe_addstr(height - 2, 2, prompt, width - 4, 1, True)
            self._draw_footer(self._footer_text())
        self.screen.refresh()

    def _draw_shell_output(self, width: int, height: int) -> None:
        output_bottom = max(4, height - 4)
        visible_height = max(1, output_bottom - 4)
        rendered: List[Tuple[str, str]] = []
        wrap_width = max(12, width - 7)
        for text, style in self.output_lines:
            chunks = textwrap.wrap(
                self._clean_text(text),
                width=wrap_width,
                replace_whitespace=False,
                drop_whitespace=False,
                break_long_words=True,
                break_on_hyphens=False,
            ) or [""]
            rendered.extend((chunk, style) for chunk in chunks)
        for index, (text, style) in enumerate(rendered[-visible_height:]):
            self._safe_addstr(4 + index, 3, text, width - 5, self._style_pair(style))

    def _draw_menu_view(self, width: int, height: int) -> None:
        items = self._items_for_view()
        title = {
            "desktop": "C_A OS / MENU PRINCIPAL",
            "applications": "APLICAÇÕES LOCAIS",
            "games": "CATÁLOGO DE JOGOS  /  load",
            "files": "ÁREA DE TRABALHO / data/workspace",
            "settings": "DEFINIÇÕES DO TERMINAL",
        }.get(self.view, "C_A OS")
        self._safe_addstr(4, 3, title, width - 5, 2, True)
        sidebar_width = max(20, min(32, width // 3))
        divider_x = min(width - 1, sidebar_width)
        for row in range(5, max(5, height - 4)):
            self._safe_addstr(row, divider_x, "|", 1, 0)
        self._safe_addstr(6, 3, "↑/↓ selecionar", sidebar_width - 5, 0)
        self._safe_addstr(7, 3, "Enter abrir", sidebar_width - 5, 0)
        max_rows = max(1, height - 14)
        for index, item in enumerate(items[:max_rows]):
            label = item[0]
            row = 9 + index
            is_selected = index == self.selected_index
            marker = "> " if is_selected else "  "
            self._safe_addstr(
                row,
                3,
                marker + label,
                sidebar_width - 5,
                1 if is_selected else 0,
                is_selected,
            )
        if items:
            selected = items[self.selected_index % len(items)]
            detail_x = divider_x + 3
            detail_width = width - detail_x - 3
            if detail_width > 8:
                self._safe_addstr(7, detail_x, "SELEÇÃO", detail_width, 4)
                self._safe_addstr(9, detail_x, selected[0], detail_width, 1, True)
                description_lines = textwrap.wrap(
                    selected[1], max(12, detail_width), break_long_words=True
                )
                for line_number, line in enumerate(description_lines[:4]):
                    self._safe_addstr(11 + line_number, detail_x, line, detail_width, 0)
                if self.view == "games":
                    slug = selected[2].split(":", 1)[1] if selected[2].startswith("load:") else ""
                    if slug:
                        self._safe_addstr(17, detail_x, "Comando: load " + slug, detail_width, 2)
                    if self.game_message:
                        self._safe_addstr(19, detail_x, self.game_message, detail_width, 4)

    def _draw_game_view(self, height: int) -> None:
        if self.active_game is None:
            return
        title = "ADIVINHA O NÚMERO" if self.active_game.slug == "guess" else "CONTA RELÂMPAGO"
        self._draw_center(5, title, 1, bold=True)
        if self.active_game.slug == "guess":
            body = [
                "Estou a pensar num número entre 1 e 20.",
                "Tentativas: " + str(self.active_game.attempts),
            ]
        else:
            body = [
                str(self.active_game.left) + " + " + str(self.active_game.right) + " = ?",
                "Pontuação: " + str(self.active_game.score),
            ]
        for offset, line in enumerate(body):
            self._draw_center(8 + offset * 2, line, 0)
        self._draw_center(min(height - 6, 14), self.game_message, 2)

    def _read_command(self, username: str) -> Optional[str]:
        if self.active_game is not None:
            prompt = "guess> " if self.active_game.slug == "guess" else "math> "
        else:
            prompt = "C_A:" + username + "> "
        return self._read_line(prompt, max_length=4096)

    def _read_prompt(self, prompt: str) -> str:
        result = self._read_line(prompt, max_length=4096)
        return result or ""

    def _read_password(self, prompt: str) -> str:
        result = self._read_line(prompt, hidden=True, max_length=256)
        return result or ""

    def _read_field(
        self, prompt: str, hidden: bool = False, max_length: int = 1024
    ) -> Optional[str]:
        return self._read_line(prompt, hidden=hidden, max_length=max_length)

    def _read_line(
        self, prompt: str, hidden: bool = False, max_length: int = 1024
    ) -> Optional[str]:
        value = ""
        while True:
            if self.username:
                self._draw_terminal(prompt, value, hidden)
                y = self.screen.getmaxyx()[0] - 2
                x = min(self.screen.getmaxyx()[1] - 2, len(prompt) + 2)
                try:
                    self.screen.move(max(0, y), max(0, x + min(len(value), max_length)))
                except curses.error:
                    pass
            else:
                self.screen.erase()
                self._draw_login("")
                y = min(self.screen.getmaxyx()[0] - 2, max(4, self.cursor_y))
                x = min(self.screen.getmaxyx()[1] - 2, len(prompt) + 2)
                try:
                    self.screen.move(y, 0)
                    self.screen.clrtoeol()
                except curses.error:
                    pass
                self._safe_addstr(y, 2, prompt, self.screen.getmaxyx()[1] - 4, 2)
                visible = "*" * len(value) if hidden else value
                self._safe_addstr(y, 2 + len(prompt), visible, self.screen.getmaxyx()[1] - len(prompt) - 4, 1)
                try:
                    self.screen.move(y, min(self.screen.getmaxyx()[1] - 2, 2 + len(prompt) + len(visible)))
                except curses.error:
                    pass
                self.screen.refresh()

            key = self.screen.get_wch()
            if key in ("\n", "\r", curses.KEY_ENTER):
                if not self.username:
                    self.cursor_y += 2
                elif not value and self.active_game is None and self.view != "shell":
                    self._activate_selection(self.username)
                    return None
                return value
            if key == "\x1b":
                if value:
                    value = ""
                    continue
                if self.active_game is not None:
                    self.active_game = None
                    self.view = "games"
                    self.game_message = "Jogo fechado."
                    continue
                if self.view != "desktop":
                    self.view = "desktop"
                    self.selected_index = 0
                    continue
                return None
            if key in (curses.KEY_BACKSPACE, "\b", "\x7f"):
                value = value[:-1]
                continue
            if not value and self.username and self.active_game is None:
                if key == curses.KEY_UP:
                    if self.view == "shell":
                        value = self._move_history(-1)
                    else:
                        self._move_selection(-1)
                    continue
                if key == curses.KEY_DOWN:
                    if self.view == "shell":
                        value = self._move_history(1)
                    else:
                        self._move_selection(1)
                    continue
            if isinstance(key, str) and key.isprintable() and len(value) < max_length:
                value += key
            elif key == curses.KEY_RESIZE:
                continue

    def _move_selection(self, delta: int) -> None:
        items = self._items_for_view()
        if items:
            self.selected_index = (self.selected_index + delta) % len(items)

    def _move_history(self, delta: int) -> str:
        if not self.command_history:
            return ""
        self.history_cursor = max(
            0, min(len(self.command_history), self.history_cursor + delta)
        )
        if self.history_cursor == len(self.command_history):
            return ""
        return self.command_history[self.history_cursor]

    def _activate_selection(self, username: str) -> None:
        items = self._items_for_view()
        if not items:
            return
        self.selected_index %= len(items)
        action = items[self.selected_index][2]
        if action.startswith("view:"):
            self.view = action.split(":", 1)[1]
            self.selected_index = 0
            if self.view == "shell":
                self._append_output("Terminal pronto. Escreve help para os comandos.", "system")
            return
        if action == "logout":
            self.logout_requested = True
        elif action.startswith("command:"):
            self.view = "shell"
            self._execute_command(username, action.split(":", 1)[1])
        elif action.startswith("load:"):
            self._start_game(action.split(":", 1)[1])
        elif action.startswith("file:"):
            self._open_file_selection(int(action.split(":", 1)[1]))
        elif action == "file-back":
            workspace = self.backend.workspace_path.resolve()
            if self.file_folder.resolve() != workspace:
                self.file_folder = self.file_folder.parent
            else:
                self.view = "desktop"
            self.selected_index = 0
        elif action == "toggle:safe":
            self.backend.safe_mode = not self.backend.safe_mode
        elif action == "toggle:palette":
            self.light_mode = not self.light_mode

    def _start_game(self, slug: str) -> None:
        self.active_game = start_game(slug, self.rng)
        self.view = "games"
        self.selected_index = next(
            (index for index, game in enumerate(GAME_CATALOG) if game.slug == slug),
            0,
        )
        self.game_message = (
            "Número de 1 a 20. Escreve q para voltar."
            if slug == "guess"
            else "Resolve a soma. Escreve q para voltar."
        )

    def _handle_game_input(self, answer: str) -> None:
        if self.active_game is None:
            return
        if answer.strip().lower() in {"q", "quit", "exit"}:
            self.active_game = None
            self.view = "games"
            self.game_message = "Jogo fechado."
            return
        self.game_message, finished = submit_game_answer(
            self.active_game, answer, self.rng
        )
        if finished:
            self.active_game = None
            self.view = "games"

    def _footer_text(self) -> str:
        if self.active_game is not None:
            return "Escreve a resposta  |  q/Esc voltar  |  off sair"
        if self.view == "shell":
            return "Enter executar  |  ↑/↓ histórico  |  Esc menu  |  off sair"
        return "↑/↓ selecionar  |  Enter abrir  |  Esc menu inicial  |  load <jogo>"

    def _append_output(self, text: str, style: str = "output") -> None:
        for line in str(text).splitlines() or [""]:
            self.output_lines.append((line, style))
        if self.username and self.screen is not None:
            self._draw_terminal()

    def _draw_footer(self, text: str) -> None:
        height, width = self.screen.getmaxyx()
        if height > 0:
            self._safe_addstr(height - 1, 2, text, width - 4, 0)

    def _draw_center(self, y: int, text: str, pair: int, bold: bool = False) -> None:
        width = self.screen.getmaxyx()[1]
        x = max(2, (width - len(text)) // 2)
        self._safe_addstr(y, x, text, width - x - 2, pair, bold)

    def _draw_message_screen(self, message: str) -> None:
        self.screen.erase()
        self._draw_center(max(1, self.screen.getmaxyx()[0] // 2), message, 2)
        self._draw_footer("Pressiona qualquer tecla para fechar")
        self.screen.refresh()

    def _wait_for_key(self) -> None:
        self._draw_footer("Pressiona qualquer tecla para continuar")
        self.screen.refresh()
        self.screen.get_wch()

    def _style_pair(self, style: str) -> int:
        if style == "command":
            return 1
        if style == "system":
            return 2
        if style == "error":
            return 3
        if style == "warning":
            return 4
        return 0

    @staticmethod
    def _clean_text(text: str) -> str:
        return "".join(
            character
            if character in "\t" or not unicodedata.category(character).startswith("C")
            else " "
            for character in text
        )

    def _safe_addstr(
        self, y: int, x: int, text: str, limit: int, pair: int, bold: bool = False
    ) -> None:
        if limit <= 0 or y < 0 or x < 0:
            return
        attributes = curses.color_pair(pair) if curses.has_colors() and pair else curses.A_NORMAL
        if bold or self.light_mode:
            attributes |= curses.A_BOLD
        try:
            self.screen.addnstr(y, x, self._clean_text(text), limit, attributes)
        except (curses.error, UnicodeError):
            pass