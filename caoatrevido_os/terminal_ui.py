"""Full-screen text interface for a real terminal emulator window."""

import curses
import textwrap
import unicodedata
from pathlib import Path
from typing import Any, List, Optional, Tuple

from .cli import TerminalApp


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
        )
        self.screen: Any = None
        self.output_lines: List[Tuple[str, str]] = []
        self.username = ""
        self.cursor_y = 0
        self.light_mode = False
        self.should_exit = False

    def run(self) -> None:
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
                username = self._login()
                if username is None:
                    break
                self.username = username
                self.backend.safe_mode = False
                if not self._session(username):
                    break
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
        first_run = not self.backend.store.has_accounts()
        while True:
            self._draw_login(first_run, "")
            self.cursor_y = max(8, self.screen.getmaxyx()[0] // 2 - 2)
            username = self._read_field("Utilizador: ", max_length=32)
            if username is None:
                return None
            password = self._read_field("Palavra-passe: ", hidden=True, max_length=256)
            if password is None:
                return None
            if first_run:
                confirmation = self._read_field(
                    "Confirmar palavra-passe: ", hidden=True, max_length=256
                )
                if confirmation is None:
                    return None
                if password != confirmation:
                    self._draw_login(first_run, "As palavras-passe não coincidem.")
                    self._wait_for_key()
                    continue
                try:
                    self.backend.store.create_account(username, password)
                except ValueError as error:
                    self._draw_login(first_run, str(error))
                    self._wait_for_key()
                    continue
                self._append_output("Conta criada. Bem-vindo, " + username + ".", "system")
                return username
            if self.backend.store.verify_account(username, password):
                self._append_output("Sessão iniciada para " + username + ".", "system")
                return username
            self._draw_login(first_run, "Utilizador ou palavra-passe incorretos.")
            self._wait_for_key()

    def _session(self, username: str) -> bool:
        self._append_output("Sessão local iniciada. Use off para sair.", "system")
        for command, output in self.backend.store.get_history(username, limit=8):
            self._append_output("C_A> " + command, "command")
            self._append_output(output, "output")

        while True:
            command = self._read_command(username)
            if command is None:
                continue
            if not command.strip():
                continue
            self._append_output("C_A:" + username + "> " + command, "command")
            result = self.backend.engine.execute(
                command, safe_mode=self.backend.safe_mode
            )
            if result.output:
                self._append_output(result.output, "output")
            if result.safe_mode is not None:
                self.backend.safe_mode = result.safe_mode
            self.backend.store.add_history(username, command, result.output)
            if result.action == "logout":
                self.backend.firebase_logout()
                self._append_output("Sessão local terminada.", "system")
                self.username = ""
                return True
            if result.action == "toggle_ui":
                self.light_mode = not self.light_mode
            if not self.backend.perform_action(result, username):
                self.backend.firebase_logout()
                self.should_exit = True
                return False

    def _draw_login(self, first_run: bool, error: str) -> None:
        self.screen.erase()
        height, width = self.screen.getmaxyx()
        self._draw_header("C_A OS  /  LOCAL SESSION")
        title = "CRIAR CONTA LOCAL" if first_run else "INICIAR SESSAO"
        self._draw_center(max(3, height // 2 - 6), "C_A OS", 1, bold=True)
        self._draw_center(max(5, height // 2 - 4), title, 2)
        self._draw_center(max(6, height // 2 - 3), "Os dados ficam nesta pasta. A palavra-passe nunca aparece.", 0)
        if width >= 50:
            self._draw_center(max(7, height // 2 - 2), "-" * min(48, width - 8), 0)
        if error:
            self._draw_center(min(height - 3, height // 2 + 5), error, 3)
        self._draw_footer("Esc cancela  |  Ctrl+C encerra  |  off fecha C_A OS")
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

        output_bottom = max(4, height - 4)
        visible_height = max(1, output_bottom - 4)
        rendered: List[Tuple[str, str]] = []
        wrap_width = max(12, width - 7)
        for text, style in self.output_lines:
            clean_text = self._clean_text(text)
            chunks = textwrap.wrap(
                clean_text,
                width=wrap_width,
                replace_whitespace=False,
                drop_whitespace=False,
                break_long_words=True,
                break_on_hyphens=False,
            ) or [""]
            rendered.extend((chunk, style) for chunk in chunks)
        for index, (text, style) in enumerate(rendered[-visible_height:]):
            pair = self._style_pair(style)
            self._safe_addstr(4 + index, 3, text, width - 5, pair)

        if height >= 3:
            self._safe_addstr(height - 3, 0, "-" * max(0, width - 1), width - 1, 0)
            prompt = prompt_text + ("*" * len(input_text) if hidden else input_text)
            self._safe_addstr(height - 2, 2, prompt, width - 4, 1, True)
            self._draw_footer("Enter executa  |  Esc limpa a linha  |  off fecha C_A OS")
        self.screen.refresh()

    def _read_command(self, username: str) -> Optional[str]:
        return self._read_line("C_A:" + username + "> ", max_length=4096)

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
                self._draw_login(not self.backend.store.has_accounts(), "")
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
                return value
            if key == "\x1b":
                if value:
                    value = ""
                    continue
                return None
            if key in (curses.KEY_BACKSPACE, "\b", "\x7f"):
                value = value[:-1]
                continue
            if isinstance(key, str) and key.isprintable() and len(value) < max_length:
                value += key
            elif key == curses.KEY_RESIZE:
                continue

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
        if bold:
            attributes |= curses.A_BOLD
        try:
            self.screen.addnstr(y, x, self._clean_text(text), limit, attributes)
        except (curses.error, UnicodeError):
            pass